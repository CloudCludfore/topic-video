"""Bối cảnh nướng sẵn cho renderer "film" (three.js Phim): liệt kê, kiểm tra, nướng bằng Blender.

    python -m robo_runner.film_sets list
    python -m robo_runner.film_sets build <tên> [bước…]     (các bước: canh hinh tex lm probe hop; bỏ trống = tất cả)
    python -m robo_runner.film_sets build-many <tên> <tên>…
    python robo_runner/film_sets.py xem <thư mục có canh.py> [--out <thư mục, mặc định <thư mục>/xem>] [--dep] [--ngang] [--goc toan,tu_trai]
        dựng thử + tự kiểm + ảnh nháp (~40 s); agent SETS dùng lệnh này để nhìn ảnh rồi sửa
    python robo_runner/film_sets.py kho <thư mục có canh.py>      so món đồ mới của phòng với kho đồ (film_kho.py)

Nguồn (vào git): remotion/film/sets/<tên>/{canh.py, set.json}. Dữ liệu nướng (KHÔNG vào git, ~370 MB mỗi bối cảnh):
remotion/film/data/<tên>/. Máy mới, hoặc đổi đồ đạc/đèn trong canh.py → chạy lại build (vài phút, cần GPU).
"""
import ast
import array
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "remotion" / "film"
STEPS = ("canh", "hinh", "tex", "lm", "probe", "hop")
FILES = ("canh.json", "lm.json", "lut.bin", "sh.bin", "pano.bin", "san.v.bin", "do.v.bin", "san_c.png", "san_nr.png", "do_c.png",
         "do_nr.png", "san_l.bin", "do_l.bin")
NAME_RE = re.compile(r"[a-z][a-z0-9_]{1,39}")
MAX_NEW = 2  # số bối cảnh mới tối đa mỗi video
TRUNG_PHONG = .7  # phòng mới có từng này phần loại đồ giống một phòng trong kho: phải nêu lý do


def blender() -> str:
    """FILM_BLENDER nếu có, không thì bản Blender mới nhất cài ở Program Files, không thì BLENDER_EXE."""
    if os.getenv("FILM_BLENDER"):
        return os.environ["FILM_BLENDER"]
    base = Path(os.getenv("ProgramFiles", "C:/Program Files")) / "Blender Foundation"
    ver = lambda p: tuple(int(x) for x in re.findall(r"\d+", p.parent.name))  # noqa: E731
    found = sorted(base.glob("Blender */blender.exe"), key=ver)
    return str(found[-1]) if found else os.getenv("BLENDER_EXE", "blender")


def sets(root: Path = ROOT) -> dict[str, dict]:
    """{tên: set.json} của mọi bối cảnh có nguồn."""
    return {f.parent.name: json.loads(f.read_text(encoding="utf-8")) for f in sorted((root / "sets").glob("*/set.json"))}


def missing(name: str, root: Path = ROOT) -> list[str]:
    """File dữ liệu nướng còn thiếu; rỗng = dùng được ngay."""
    return [f for f in (*FILES, *_dong_files(name, root)) if not (root / "data" / name / f).is_file()]


def _dong_files(name: str, root: Path = ROOT) -> list[str]:
    """File nướng riêng của phòng này: đồ cử động (`movers`) và gương (`mirrors` trong set.json)."""
    try:
        c = json.loads((root / "sets" / name / "set.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    dong = c.get("movers", {})
    return ["guong.v.bin", "guong.i.bin"] * bool(c.get("mirrors")) + [f"dong_{k}{d}" for k in dong for d in (".v.bin", ".i.bin", "_c.png", "_nr.png")]


def ready(root: Path = ROOT) -> dict[str, dict]:
    return {n: c for n, c in sets(root).items() if not missing(n, root)}


def nhan_vat(root: Path = ROOT) -> dict[str, dict]:
    """Nhân vật dựng riêng trong kho (film/nhan_vat/<id>), chỉ lấy vai đủ file để render."""
    out = {}
    for f in sorted((root / "nhan_vat").glob("*/nhan_vat.json")):
        if re.fullmatch(r"[a-z][a-z0-9_]{1,63}", f.parent.name) and all((f.parent / x).is_file() for x in ("khung.json", "long.gz")):
            out[f.parent.name] = json.loads(f.read_text(encoding="utf-8"))
    return out


def _vai(root: Path) -> list[str]:
    ds = nhan_vat(root)
    if not ds:
        return []
    n = next(iter(ds))
    return ["### Custom characters (film only)",
            *(f"- `{k}` — {v['ten']}: {v['api']} Height for filmCam/frameGroup: h {v['cao']}." for k, v in ds.items()),
            f"- Use: `<NhanVat id=\"{n}\" name=\"…\" t={{t}} at={{[0, 0]}} rotz={{0}} act={{[…]}} />`. Same `act` list, `pose`, `sit`, `rotz` and `face` as Actor; `t` is required. "
            "It has no `look`, `acc` or `shirt`: clothes and colours cannot change. `look` here is the eye direction in degrees.",
            "- Write the id as a plain string (in cast.tsx or in the shot); never build it from variables, or it will not be loaded.",
            "- Use one only when the script or the user asks for that character. Ordinary people stay `<Actor>`. At most 2 custom characters in one shot (each is ~1.4 million vertices)."]


def _co(root: Path, name: str, k: str, m: dict, u: float) -> str:
    """Kích thước một món đồ cử động quanh trục của nó (đọc từ lưới đã nướng), để đạo diễn chừa đủ khoảng trống."""
    try:
        a = array.array("f", (root / "data" / name / f"dong_{k}.v.bin").read_bytes())
    except (OSError, ValueError):
        return ""
    if len(a) < 12:
        return ""
    (x0, x1), (y0, y1), (_, z1) = ((min(a[i::12]) * u, max(a[i::12]) * u) for i in range(3))
    px, py = m["at"][0] * u, m["at"][1] * u
    return f", as parked it reaches x {x0 - px:+.1f}…{x1 - px:+.1f}, y {y0 - py:+.1f}…{y1 - py:+.1f} from the pivot, top z {z1:.1f}"


def catalogue(root: Path = ROOT) -> list[str]:
    """Đoạn API3D.md: các bối cảnh nướng sẵn dùng được trên máy này, toạ độ theo đơn vị robo (kiểu Blender)."""
    out = ["## Baked film sets (use with <FilmSet name=\"…\" />)"]
    for n, c in ready(root).items():
        u, (lo, hi) = c["unit"], c["bounds"]
        out += [f"### {n} — {c['title']}", c["about"],
                f"- {'OUTDOOR set (street/lane, open sky)' if c.get('ngoai') else 'Room'}: x {lo[0] * u:.1f}…{hi[0] * u:.1f}, y {lo[1] * u:.1f}…{hi[1] * u:.1f}, height {hi[2] * u:.1f}.",
                f"- Camera must stay inside x {c['cam']['x']}, y {c['cam']['y']}, z {c['cam']['z']}. {c['cam']['note']}",
                f"  Camera: `filmCam(\"{n}\", people, {{ from }})` first (already inside the room). Any other camera: `safeCam(cam, {{ ceil: {c['cam']['z'][1]}, bounds: [{', '.join(str(v) for k in 'xy' for v in c['cam'][k])}] }})`.",
                "- Spots (filmSpot(\"%s\", \"<name>\") returns at/rotz/sit):" % n]
        out += [f"  - {k}: at {s['at']}, rotz {s['rotz']}" + (f", sit {s['sit']}" if "sit" in s else "") + f" — {s['note']}"
                for k, s in c["spots"].items()]
        out.append("- Furniture (already in the set, never rebuild it; keep people outside these boxes): " + "; ".join(
            f"{s['name']} x {s['min'][0] * u:.1f}…{s['max'][0] * u:.1f}, y {s['min'][1] * u:.1f}…{s['max'][1] * u:.1f}, top z {s['max'][2] * u:.1f}"
            for s in c["solids"]))
        if c.get("movers"):
            out.append(f"- Furniture that can MOVE (everything else is fixed): " + "; ".join(
                f"{k} = {m['name']}, pivot at [{m['at'][0] * u:.2f}, {m['at'][1] * u:.2f}], normally faces rotz {m['rotz']:g}{_co(root, n, k, m, u)}" for k, m in c["movers"].items()))
            out.append("  Before you write a path for one of them add these sizes to its pivot: two movers, or a mover and a person, that pass or stop next to each "
                       "other need a real gap between their EDGES (a train is much wider than its rails).")
            k = next(iter(c["movers"]))
            out.append(f"  Turn or slide it with `<FilmSet name=\"{n}\" keyAt={{…}} move={{{{ {k}: {{ rotz: deg }} }}}} />` (rotz is absolute and means the same as an "
                       "actor's rotz; `at: [x, y]` and `z` move it, `lean` / `pitch` in degrees tip it over sideways / forwards). Someone sitting in it: give the SAME number to the furniture and to the actor "
                       "(`const deg = keys(t, …)`; no `turn` act), and repeat the last angle in every later shot until it is turned back.")
        if c.get("mirrors"):
            m = c["mirrors"]
            out.append("- Mirrors (real reflections of the room and the actors): " + "; ".join(
                f"{k} = {q['name']}, centre [{q['at'][0] * u:.2f}, {q['at'][1] * u:.2f}, {q['at'][2] * u:.2f}], {q['w'] * u:.1f} wide × {q['h'] * u:.1f} high, "
                f"faces ({q['n'][0]:g}, {q['n'][1]:g})" for k, q in m.items()))
            out.append(f"  Someone looking into it shows their face there: put the camera behind and beside them and pass the reflected face as a point to keep: "
                       f"`const face = filmMirror(\"{n}\", [x, y, z])`, `filmCam(\"{n}\", [{{ at, h, sit }}], {{ from, keep: [face] }})` (no rotz for that person), "
                       "plus `focus: face`. Everything reflected must exist: do not leave props or people out because they are behind the camera.")
    if len(out) == 1:
        return [*out, "(none on this machine)"]
    return [*out, "### Simulated clothes (film only)",
            "- Barber cape: `<Ti sit … acc={{ barberCape: { on: keys(t, [[7, 0], [8, 1]]), color: \"#1f9d93\" } }} />` — real draped cloth for an actor sitting in a barber "
            "chair. on: 0 = not there, 0 → 1 over about 1 s = thrown over from the front and falling into place, omitted = already worn. Arms rest under it, only the head acts.",
            *_vai(root)]


def _run(args: list[str], on_line=None) -> tuple[int, str]:
    """Chạy Blender nền; on_line nhận từng dòng. Trả (mã thoát, toàn bộ log)."""
    p = subprocess.Popen([blender(), "-b", *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                         errors="replace", env={**os.environ, "PYTHONUTF8": "1"})
    log = []
    for line in p.stdout:
        log.append(line)
        if on_line:
            on_line(line.rstrip())
    return p.wait(), "".join(log)


def build(name: str, steps: tuple[str, ...] = STEPS, root: Path = ROOT) -> None:
    if not NAME_RE.fullmatch(name) or not (root / "sets" / name / "canh.py").is_file():
        raise SystemExit(f"Không có bối cảnh {name!r} trong {root / 'sets'}")
    if bad := [s for s in steps if s not in STEPS]:
        raise SystemExit(f"Bước lạ: {bad}; các bước: {STEPS}")
    work = root / "data" / ".work" / name
    print(f"Blender: {blender()}", flush=True)
    if set(steps) == set(STEPS):  # nướng lại từ đầu: bỏ bộ cũ để không bao giờ còn dữ liệu lẫn lộn hai phiên bản
        for f in FILES:
            (root / "data" / name / f).unlink(missing_ok=True)
    for step in STEPS:
        if step not in steps:
            continue
        t = time.time()
        print(f"BẮT ĐẦU {name} {step}", flush=True)
        src = {"canh": [], "hop": ["--factory-startup"], "hinh": [str(work / "canh.blend")]}.get(step, [str(work / "gop.blend")])
        rc, log = _run([*src, "--python-exit-code", "1", "-P", str(root / "tools" / "xuat.py"), "--", name, step])
        lines = [x for x in log.splitlines() if x.startswith("## ")]
        print("\n".join(lines), flush=True)
        if rc or not lines or "XONG" not in lines[-1]:
            raise SystemExit(f"Bước {step} lỗi:\n" + log[-3000:])
        print(f"{step}: {time.time() - t:.0f} s", flush=True)
    if set(steps) == set(STEPS) and (lack := missing(name, root)):
        raise SystemExit(f"Nướng xong nhưng còn thiếu: {lack}")


# ---------- bối cảnh mới do agent dựng (nằm trong project tới khi user duyệt) ----------

def source_hash(d: Path) -> str:
    """Dấu của mã dựng cảnh (mọi file .py trong thư mục): ảnh nháp chỉ có giá trị với đúng bản mã đã render."""
    h = hashlib.sha256()
    for f in sorted(d.glob("*.py")):
        h.update(f.name.encode() + f.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


def xem(src: Path, out: Path, dep: bool = False, co: str = "720x1280", goc: str = "all", root: Path = ROOT) -> dict:
    """Dựng thử một bối cảnh: ảnh từng góc + sheet.jpg + xem.json {loi, chu_y, anh, hash, dep} trong out."""
    from PIL import Image, ImageDraw
    if not (src / "canh.py").is_file():
        raise SystemExit(f"Không có {src / 'canh.py'}")
    out.mkdir(parents=True, exist_ok=True)
    dau = source_hash(src)
    loi, chu_y, anh = [], [], []

    def line(x: str) -> None:
        if not x.startswith("## "):
            return
        x = x[3:]
        (loi if x.startswith("! LỖI") else chu_y if x.startswith("! chú ý") else []).append(x[2:])
        if x.startswith("ẢNH "):
            anh.extend(q for q in x[4:].split(",") if q)
        print(x, flush=True)
    rc, log = _run(["--factory-startup", "--python-exit-code", "1", "-P", str(root / "tools" / "xem.py"), "--", str(src.resolve()),
                    str(out.resolve()), "dep" if dep else "nhanh", co, goc], line)
    if rc or not anh:
        i = log.find("Traceback")
        loi.append("canh.py không chạy được")
        print("! LỖI: canh.py không chạy được\n" + (log[i:i + 3000] if i >= 0 else log[-2000:]), flush=True)
    else:
        ims = [Image.open(out / f"{n}.png").convert("RGB") for n in anh]
        h = 640
        ims = [i.resize((round(i.width * h / i.height), h)) for i in ims]
        cot = 4 if ims[0].width < h else 2
        w = max(i.width for i in ims) + 6
        sh = Image.new("RGB", (w * min(cot, len(ims)) - 6, (h + 6) * -(-len(ims) // cot) - 6), "white")
        for k, i in enumerate(ims):
            x, y = (k % cot) * w, (k // cot) * (h + 6)
            sh.paste(i, (x, y))
            ImageDraw.Draw(sh).text((x + 6, y + 6), anh[k], fill="yellow", stroke_width=2, stroke_fill="black")
        sh.save(out / "sheet.jpg", quality=88)
        print(f"Ảnh ghép: {(out / 'sheet.jpg').as_posix()}", flush=True)
    r = {"loi": loi, "chu_y": chu_y, "anh": anh, "hash": dau, "dep": dep, "du_goc": goc == "all"}
    (out / "xem.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    return r


def install(src: Path, project: str, root: Path = ROOT) -> str:
    """Đưa bối cảnh đã duyệt từ project vào kho remotion/film/sets/<tên>. Không ghi đè bối cảnh của project khác."""
    name = src.name
    if not NAME_RE.fullmatch(name):
        raise ValueError(f"Tên bối cảnh không hợp lệ: {name!r}")
    dst = root / "sets" / name
    if dst.is_dir() and owner(name, root) != project:
        raise ValueError(f"Kho đã có bối cảnh {name} của nơi khác; đặt tên khác")
    if dst.is_dir() and source_hash(dst) != source_hash(src):  # mã đổi: dữ liệu nướng của bản cũ không còn đúng
        for f in FILES:
            (root / "data" / name / f).unlink(missing_ok=True)
    dst.mkdir(parents=True, exist_ok=True)
    for f in dst.glob("*.py"):
        f.unlink()
    for f in [*src.glob("*.py"), src / "set.json"]:
        shutil.copyfile(f, dst / f.name)
    (dst / "nguon.txt").write_text(project + "\n", encoding="utf-8")
    if (src / "xem" / "toan.png").is_file():
        anh_phong(src / "xem" / "toan.png", dst / "anh.jpg")
    return name


def anh_phong(src: Path, dst: Path) -> None:
    """Ảnh đại diện của phòng trong kho (màn hình Kho); ảnh nguồn hỏng thì thôi, không cản việc cất phòng."""
    from PIL import Image
    try:
        im = Image.open(src).convert("RGB")
        im.thumbnail((540, 960))
        im.save(dst, quality=86)
    except OSError:
        pass


def owner(name: str, root: Path = ROOT) -> str:
    """Project đã dựng bối cảnh này (sets/<tên>/nguon.txt); rỗng nếu là bối cảnh gốc của kho."""
    try:
        return (root / "sets" / name / "nguon.txt").read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def plan(d: Path, root: Path = ROOT, project: str = "") -> tuple[dict, list[str]]:
    """Đọc + kiểm sets.json và bối cảnh mới của project d. Trả ({places, new, todo}, lỗi); todo = bối cảnh còn phải duyệt và nướng."""
    try:
        raw = json.loads((d / "sets.json").read_text(encoding="utf-8"))
        places, new = raw["places"], raw["new"]
        assert isinstance(places, list) and isinstance(new, list) and all(isinstance(x, dict) for x in places)
    except (OSError, ValueError, KeyError, TypeError, AssertionError):
        return {"places": [], "new": [], "todo": []}, ["thiếu sets.json hoặc sai định dạng {places: [...], new: [...]}"]
    probs = []
    new = list(dict.fromkeys(str(n) for n in new))
    places = [{k: str(x.get(k) or "")[:200] for k in ("place", "sentences", "set", "why")} for x in places[:20]]
    if not places:
        probs.append("sets.json không có địa điểm nào")
    if len(new) > MAX_NEW:
        probs.append(f"{len(new)} bối cảnh mới (tối đa {MAX_NEW})")
    ok, todo = ready(root), []
    for x in places:
        if x["set"] and x["set"] not in ok and x["set"] not in new:
            probs.append(f"{x['place']}: bối cảnh {x['set']} không có trong kho và không nằm trong new")
    for n in new:
        src = d / "sets" / n
        if not NAME_RE.fullmatch(n):
            probs.append(f"tên bối cảnh không hợp lệ: {n}")
            continue
        if n not in {x["set"] for x in places}:
            probs.append(f"{n}: không địa điểm nào dùng")
        if not (src / "canh.py").is_file():
            probs.append(f"{n}: thiếu sets/{n}/canh.py")
            continue
        if (root / "sets" / n).is_dir() and owner(n, root) != project:
            probs.append(f"{n}: trùng tên bối cảnh có sẵn trong kho; đặt tên khác")
            continue
        h = source_hash(src)
        if n in ok and source_hash(root / "sets" / n) == h:
            continue  # đã duyệt và nướng ở lần chạy trước
        todo.append(n)
        try:
            v = json.loads((src / "xem" / "xem.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            v = {}
        if v.get("hash") != h or not v.get("du_goc"):
            probs.append(f"{n}: chưa có ảnh xem thử đủ góc cho bản mã cuối")
        elif v.get("loi"):
            probs.append(f"{n}: còn {len(v['loi'])} lỗi: " + "; ".join(v["loi"][:3]))
        elif not (src / "set.json").is_file():
            probs.append(f"{n}: thiếu set.json (canh.py phải kết thúc bằng xong(...))")
        else:
            gan, k = giong_phong(json.loads((src / "set.json").read_text(encoding="utf-8")), n, root)
            if k >= TRUNG_PHONG and not str((raw.get("different") or {}).get(n) or "").strip():
                probs.append(f"{n}: gần trùng phòng {gan} có sẵn ({round(k * 100)}% loại đồ giống nhau): dùng lại phòng đó, hoặc ghi lý do phải dựng riêng "
                             f'vào sets.json: "different": {{"{n}": "…"}}')
    return {"places": places, "new": new, "todo": todo}, probs


def giong_phong(c: dict, name: str = "", root: Path = ROOT) -> tuple[str, float]:
    """(phòng trong kho giống nhất, 0–1) theo loại đồ đạc chung; c = set.json của phòng mới, name = tên nó (không so với chính nó)."""
    do = lambda x: {re.sub(r"[\d.]+$", "", s["name"]).strip() for s in x.get("solids", [])}  # noqa: E731
    a, tot = do(c), ("", 0.0)
    for n, b in sets(root).items():
        t = do(b)
        if n != name and a and t and (k := len(a & t) / min(len(a), len(t))) > tot[1]:
            tot = (n, round(k, 2))
    return tot


def preview(d: Path, name: str) -> dict:
    """Thông tin một bối cảnh mới cho màn hình duyệt: tên, mô tả, ảnh (đường dẫn trong project), điều cần chú ý."""
    src = d / "sets" / name
    def rd(f):
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
    import film_kho
    c, v = rd(src / "set.json"), rd(src / "xem" / "xem.json")
    gan, k = giong_phong(c, name)
    so = src / "kho" / "so_sanh.jpg"
    imgs = [f"sets/{name}/xem/{n}.png" for n in v.get("anh", []) if (src / "xem" / f"{n}.png").is_file()]
    return {"name": name, "title": c.get("title", name), "about": c.get("about", ""), "images": imgs, "notes": v.get("chu_y", []) + v.get("loi", []),
            "near": f"{gan} ({round(k * 100)}% loại đồ giống nhau)" if k >= .4 else "", "props": film_kho.quyet(src),
            "compare": f"sets/{name}/kho/so_sanh.jpg" if so.is_file() else "",
            "mtime": int(max((f.stat().st_mtime for f in (src / "xem").glob("*.png")), default=0)) if (src / "xem").is_dir() else 0}


def api_text(root: Path = ROOT) -> str:
    """Danh mục hàm của bộ đồ nghề (bo_do.py + ha_noi.py + ngo_pho.py): chữ ký + docstring, cho agent SETS."""
    out = ["# Set-building toolkit (auto-extracted). In canh.py: `from bo_do import *` and `from ha_noi import *`; outdoors also `from ngo_pho import *`.",
           "Metres, Z up, camera on the -Y side. Colours are LINEAR RGB 0-1 (not sRGB): white paint is about .7, dark wood .1-.2.",
           f"Full sources (read a function when you want to vary it): {(root / 'tools').as_posix()}/bo_do.py, ha_noi.py, ngo_pho.py", ""]
    note = {"pbr": "vật liệu chung: c màu, r độ nhám, metal, var độ loang màu, scale cỡ loang, bump/bscale mặt sần (m / tần số), c2 màu loang, coat lớp bóng, sss tán xạ (nhựa, lá, hoa quả), stretch kéo vân",
            "emis": "vật liệu phát sáng màu c mạnh s", "weave": "mây tre đan, chiếu cói: màu nan c1/c2, số nan fu × fv theo UV (dùng với lathe/tam)",
            "obj": "khối tự do từ đỉnh + mặt", "box": "hộp từ góc a đến góc b, bo cạnh bevel", "lathe": "tiện tròn quanh Z theo biên dạng [(bán kính, z)…] (bát, chai, chậu, đèn)",
            "tube": "ống đi qua các điểm; r một số hoặc danh sách (thuôn)", "ring": "vòng tròn bán kính R, ống r", "text": "chữ nổi tiếng Việt; đứng trên tường: rot=(pi/2,0,0)",
            "join": "gộp nhiều khối thành một", "copy": "bản sao rẻ của một vật", "pot": "nồi nhôm/inox có vung, quai", "bowl": "bát sứ viền xanh", "basket": "rổ rá tre",
            "greens": "bó rau: n lá, dài L, xoè spread", "stool": "ghế nhựa thấp", "garlic": "củ tỏi", "chili": "quả ớt", "leafmesh": "(đỉnh, mặt) một chiếc lá L × W"}  # hàm gốc của căn bếp; hàm không có mô tả = nội bộ, không liệt kê
    for f in ("bo_do.py", "ha_noi.py", "ngo_pho.py"):
        src = (root / "tools" / f).read_text(encoding="utf-8")
        tree = ast.parse(src)
        out += [f"## {f}", (ast.get_docstring(tree) or "").strip(), ""]
        for x in tree.body:
            if not isinstance(x, ast.FunctionDef) or x.name.startswith("_"):
                continue
            doc = ast.get_docstring(x) or note.get(x.name)
            if doc:
                out.append(f"- `{x.name}({ast.unparse(x.args)})` — {' '.join(doc.split())}")
        out.append("")
    import film_kho
    return "\n".join(out + [film_kho.api_text(root)])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    if a[:1] == ["build"] and len(a) > 1:
        build(a[1], tuple(a[2:]) or STEPS)
    elif a[:1] == ["build-many"] and len(a) > 1:
        _p = Path(a[a.index("--kho") + 1]) if "--kho" in a else None  # project vừa được duyệt: nướng xong thì cất đồ mới của nó
        _ds = a[1:a.index("--kho")] if _p else a[1:]
        for _n in _ds:
            build(_n)
        for _n in _ds if _p else ():
            print(f"BẮT ĐẦU {_n} kho", flush=True)
            try:
                import film_kho
                print("KHO " + (", ".join(film_kho.cat(_p / "sets" / _n, _p.name)) or "không có món mới"), flush=True)
            except Exception as e:  # cất đồ là việc phụ: hỏng thì phòng vẫn dùng được
                print(f"KHO lỗi: {e}", flush=True)
    elif a[:1] == ["kho"] and len(a) == 2:
        import film_kho
        film_kho.in_kiem(Path(a[1]))
    elif a[:1] == ["xem"] and len(a) > 1:
        _s = Path(a[1])
        _o = Path(a[a.index("--out") + 1]) if "--out" in a else _s / "xem"
        _g = a[a.index("--goc") + 1] if "--goc" in a else "all"
        sys.exit(1 if xem(_s, _o, "--dep" in a, "1280x720" if "--ngang" in a else "720x1280", _g)["loi"] else 0)
    else:
        for _n, _c in sets().items():
            _m = missing(_n)
            print(f"{_n}: {_c['title']} — " + ("sẵn sàng" if not _m else f"chưa nướng (thiếu {len(_m)} file); chạy: build {_n}"))
