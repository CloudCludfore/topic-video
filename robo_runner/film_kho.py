"""Kho đồ dùng chung cho bối cảnh Phim: tách món đồ mới từ một phòng vừa dựng, so trùng với kho, cất món thật sự mới.

    python robo_runner/film_kho.py kiem <sets/<tên>>          đo, chụp, so với kho → <tên>/kho/{kho.json, so_sanh.jpg}
    python robo_runner/film_kho.py cat <sets/<tên>> <project>  cất các món mới (bước nướng tự gọi, sau khi user đã duyệt)
    python robo_runner/film_kho.py danh-muc                   liệt kê mọi món (bộ đồ nghề + kho)

Kho (vào git): remotion/film/kho/<tên>.py + .json (mô tả, số đo) + .jpg. Món đã cất không bao giờ bị ghi đè: phòng cũ có thể đang dùng nó.
Mức trùng do máy tính: "giong_het" (cùng mã, hoặc cùng tên + hình + cỡ) không bao giờ được cất; "nghi" chỉ được cất khi agent đã nhìn ảnh
đặt cạnh nhau và ghi lý do trong <tên>/kho_chon.json; "moi" được cất, trừ khi agent ghi là đồ riêng của câu chuyện.
"""
import ast
import hashlib
import json
import re
import shutil
import sys
import tempfile
import time
import unicodedata
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import film_sets

ROOT = film_sets.ROOT
KHO = ROOT / "kho"
BO_QUA = {"text", "obj", "box", "lathe", "tube", "ring", "join", "copy", "light"}
BO_DO_MAU = {"pot": {"R": .12, "H": .13}, "bowl": {}, "basket": {"R": .16, "H": .1}, "greens": {"n": 9, "L": .28, "spread": .4},
             "garlic": {}, "chili": {"rot": [0, 0, 0]}}
BO_DO_TEN = {"pot": "nồi có vung", "bowl": "bát sứ", "basket": "rổ tre", "greens": "bó rau", "garlic": "củ tỏi", "chili": "quả ớt",
             "ve_ho_guom": "tranh Hồ Gươm", "ve_pho_co": "tranh phố cổ", "ve_tv": "hình trên tivi", "o_dien": "ổ điện, công tắc", "bo_wifi": "bộ phát wifi"}
VAT_LIEU = {"anh_ve", "pbr", "emis", "weave", "son_tuong", "gach_men", "granito", "san_go", "gach_bong", "gach_op", "go", "vai", "da_hat"}
TU_CHUNG = set("một hai ba bốn mấy cái chiếc bộ món đồ và có của cho kiểu nhỏ to lớn cũ mới tự dựng".split())


# ---------- tách món đồ khỏi mã của một phòng ----------

def _ten_dung(n: ast.AST) -> set[str]:
    return {x.id for x in ast.walk(n) if isinstance(x, ast.Name)}


def _chu(n: ast.AST) -> set[str]:
    return {x.value for x in ast.walk(n) if isinstance(x, ast.Constant) and isinstance(x.value, str)}


def _bieu_thuc(n: ast.AST):
    try:
        return ast.literal_eval(n)
    except (ValueError, TypeError, SyntaxError):
        return None


def _ghep_chu(n: ast.AST) -> str | None:
    """Chuỗi hằng, kể cả ghép "go_" + "x"."""
    if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
        a, b = _ghep_chu(n.left), _ghep_chu(n.right)
        return a + b if a is not None and b is not None else None
    return n.value if isinstance(n, ast.Constant) and isinstance(n.value, str) else None


class _Thay(ast.NodeTransformer):
    def __init__(self, ten, gia):
        self.ten, self.gia = ten, gia

    def visit_Name(self, n):
        return ast.Constant(self.gia) if n.id == self.ten else n


def _loi_goi(f: ast.AST | None) -> list[ast.Call]:
    """Mọi lời gọi hàm theo tên trong f; vòng lặp trên hằng (for t in "xyz") được trải ra từng lần."""
    if f is None:
        return []
    ra = []
    for n in ast.iter_child_nodes(f):
        lap = _bieu_thuc(n.iter) if isinstance(n, ast.For) and isinstance(n.target, ast.Name) else None
        if isinstance(lap, (str, tuple, list)) and len(lap) <= 20 and all(isinstance(g, (str, int, float)) for g in lap):
            for g in lap:
                than = ast.parse(ast.unparse(ast.Module(n.body, [])))
                ra += _loi_goi(_Thay(n.target.id, g).visit(than))
            continue
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
            ra.append(n)
        ra += _loi_goi(n)
    return ra


def tach(src: Path, root: Path = ROOT) -> tuple[list[dict], list[dict]]:
    """Đọc mọi .py của phòng. Trả (món tách được [{id, loai, ten, mo_ta, ma, them}], hàm không tách được [{id, ly_do}])."""
    dinh, nhap, build, noi_bo = {}, [], None, {f.stem for f in src.glob("*.py")}
    for f in sorted(src.glob("*.py")):
        try:
            tree = ast.parse(f.read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeDecodeError):
            continue
        for x in tree.body:
            if isinstance(x, ast.FunctionDef):
                if x.name == "build":
                    build = x
                else:
                    dinh[x.name] = x
            elif isinstance(x, ast.Assign) and all(isinstance(t, ast.Name) for t in x.targets):
                dinh.update({t.id: x for t in x.targets})
            elif isinstance(x, ast.Import) or isinstance(x, ast.ImportFrom) and x.module not in noi_bo | {"kho_do"}:
                nhap.append(ast.unparse(x))
    kho = {f.stem for f in (root / "kho").glob("[a-z]*.py")}
    vl, goi_mau = {}, {}  # vật liệu build() tạo riêng; ví dụ gọi từng hàm
    for x in _loi_goi(build):
        goi_mau.setdefault(x.func.id, x)
        # vật liệu tạo ngay trong build(), hoặc trong hàm gom vật liệu mà build() gọi (vat_lieu_quan() chẳng hạn)
        f = dinh.get(x.func.id)
        for y in [x, *(_loi_goi(f) if isinstance(f, ast.FunctionDef) and "khoi" not in _ten_dung(f) and "new" not in _ten_dung(f) else [])]:
            t = _ghep_chu(y.args[0]) if y.args else None
            if t and (y.func.id in VAT_LIEU or isinstance(dinh.get(y.func.id), ast.FunctionDef) and "new" in _ten_dung(dinh[y.func.id])):
                vl[t] = y
    mon, hong = [], []
    for ten, x in dinh.items():
        if not isinstance(x, ast.FunctionDef) or ten.startswith("_"):
            continue
        a, dung = x.args.args, _ten_dung(x)
        la_anh = ten.startswith("ve_") and len(a) == len(x.args.defaults)
        if not la_anh and "khoi" not in dung:
            continue  # hàm phụ trợ, vật liệu
        if not la_anh and (not a or a[0].arg != "loc"):
            hong.append({"id": ten, "ly_do": "gắn chết vào phòng này (tham số đầu không phải loc)"})
            continue
        can, hang, rieng = {ten}, [ten], {}  # mọi hàm/hằng/vật liệu mà món này cần
        while hang:
            n = dinh[hang.pop()]
            nut = [n] + [vl[c] for c in _chu(n) if c in vl]
            rieng.update({c: vl[c] for c in _chu(n) if c in vl})
            for d in {d for y in nut for d in _ten_dung(y)} & dinh.keys() - can:
                can.add(d)
                hang.append(d)
        if "PHONG" in {d for c in can for d in _ten_dung(dinh[c])}:
            hong.append({"id": ten, "ly_do": "tính vị trí theo kích thước phòng này"})
            continue
        them = {}
        bat_buoc = [q.arg for q in a[:len(a) - len(x.args.defaults)] if q.arg not in ("loc", "yaw")]
        if bat_buoc and (g := goi_mau.get(ten)):
            gia = {q.arg: _bieu_thuc(v) for q, v in zip(a, g.args)} | {k.arg: _bieu_thuc(k.value) for k in g.keywords if k.arg}
            them = {k: gia[k] for k in bat_buoc if gia.get(k) is not None}
        if thieu := [k for k in bat_buoc if k not in them]:
            hong.append({"id": ten, "ly_do": f"tham số {', '.join(thieu)} không có giá trị mặc định"})
            continue
        # mã độc lập: import + hằng/hàm phụ + món đồ, theo thứ tự trong file gốc; vật liệu riêng tạo khi cần
        tu_kho = sorted({d for c in can for d in _ten_dung(dinh[c])} & kho - dinh.keys())
        than = [ast.unparse(n) for n in dict.fromkeys(dinh[d] for d in dinh if d in can)]
        ma = "\n".join(dict.fromkeys(["from bo_do import *", "from ha_noi import *", *nhap] + [f"from kho_do import {t}" for t in tu_kho]))
        ma += "\n\n\n" + "\n\n\n".join(than) + "\n"
        if rieng:
            ma += "\n\nVAT_LIEU_RIENG = {" + ", ".join(f"{c!r}: lambda: {ast.unparse(v)}" for c, v in sorted(rieng.items())) + "}\n"
        doc = " ".join((ast.get_docstring(x) or "").split())
        mon.append({"id": ten, "loai": "anh" if la_anh else "do", "ten": _ten_mon(x), "mo_ta": doc, "ma": ma, "them": them,
                    "goi": f"{ten}({ast.unparse(x.args)})", "dau_ma": _dau_ma(x)})
    return mon, hong


def _ten_mon(x: ast.FunctionDef) -> str:
    """Tên gọi của món: chữ trong khoi("…") (kể cả khi là mặc định của tham số), không có thì đầu câu mô tả."""
    md = dict(zip([q.arg for q in x.args.args][len(x.args.args) - len(x.args.defaults):], map(_bieu_thuc, x.args.defaults)))
    for c in ast.walk(x):
        if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == "khoi" and c.args:
            t = md.get(c.args[0].id) if isinstance(c.args[0], ast.Name) else _bieu_thuc(c.args[0])
            if isinstance(t, str):
                return t
    doc = " ".join((ast.get_docstring(x) or "").split())
    return re.split(r"[:,;.(]", doc)[0][:60].strip() or x.name


def _dau_ma(x: ast.FunctionDef) -> str:
    """Dấu của mã, bỏ tên hàm và lời mô tả: chép nguyên một món rồi đổi tên vẫn bị nhận ra."""
    y = ast.parse(ast.unparse(x)).body[0]
    y.name = "f"
    if ast.get_docstring(y):
        y.body = y.body[1:]
    return hashlib.sha256(ast.dump(y).encode()).hexdigest()[:16]


# ---------- danh mục đã có: bộ đồ nghề + kho ----------

def _goc(root: Path = ROOT) -> list[dict]:
    """Món có sẵn trong bo_do.py / ha_noi.py / ngo_pho.py."""
    ra = []
    for f in ("ha_noi.py", "ngo_pho.py", "bo_do.py"):
        for x in ast.parse((root / "tools" / f).read_text(encoding="utf-8")).body:
            if not isinstance(x, ast.FunctionDef) or x.name.startswith("_") or x.name in BO_QUA:
                continue
            a, doc = x.args.args, " ".join((ast.get_docstring(x) or "").split())
            la_anh = x.name.startswith("ve_") and len(a) == len(x.args.defaults)
            if f == "bo_do.py" and x.name not in BO_DO_MAU or f != "bo_do.py" and not la_anh and not (a and a[0].arg == "loc"):
                continue
            ra.append({"id": x.name, "loai": "anh" if la_anh else "do", "ten": BO_DO_TEN.get(x.name) or _ten_mon(x), "mo_ta": doc, "nguon": f,
                       "py": str(root / "tools" / f), "them": BO_DO_MAU.get(x.name, {}), "goi": f"{x.name}({ast.unparse(x.args)})", "dau_ma": _dau_ma(x)})
    return ra


def _do(viec: list[dict], out: Path, root: Path = ROOT) -> dict:
    """Đo + chụp nhiều món trong một lần mở Blender."""
    out.mkdir(parents=True, exist_ok=True)
    f = out / "viec.json"
    f.write_text(json.dumps([{k: v[k] for k in ("id", "py", "loai", "them")} | {"ham": v["id"]} for v in viec], ensure_ascii=False), encoding="utf-8")
    (out / "do.json").unlink(missing_ok=True)
    rc, log = film_sets._run(["--factory-startup", "--python-exit-code", "1", "-P", str(root / "tools" / "do_mon.py"), "--", str(f.resolve()), str(out.resolve())])
    f.unlink(missing_ok=True)
    if rc or not (out / "do.json").is_file():
        raise RuntimeError("Đo món đồ lỗi:\n" + log[-2000:])
    ra = json.loads((out / "do.json").read_text(encoding="utf-8"))
    (out / "do.json").unlink()
    return ra


def danh_muc(root: Path = ROOT, do: bool = True) -> dict[str, dict]:
    """{id: món} của bộ đồ nghề và kho, kèm số đo + ảnh. Bộ đồ nghề được đo lại khi mã của nó đổi (do=False: chỉ dùng số đã có)."""
    goc_dir = root / "kho" / "_goc"
    goc = _goc(root)
    try:
        cu = json.loads((goc_dir / "goc.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cu = {}
    can = [m for m in goc if cu.get(m["id"], {}).get("dau_ma") != m["dau_ma"] or not (goc_dir / f"{m['id']}.jpg").is_file()]
    if can and do:
        so = _do(can, goc_dir, root)
        cu = {m["id"]: cu[m["id"]] for m in goc if m["id"] in cu} | {m["id"]: {"dau_ma": m["dau_ma"], **so[m["id"]]} for m in can}
        (goc_dir / "goc.json").write_text(json.dumps(cu, ensure_ascii=False), encoding="utf-8", newline="\n")
    ra = {m["id"]: {**m, **cu[m["id"]], "anh": str(goc_dir / f"{m['id']}.jpg")} for m in goc if "hinh" in cu.get(m["id"], {})}
    for f in sorted((root / "kho").glob("[a-z]*.json")):
        if f.with_suffix(".py").is_file():
            m = json.loads(f.read_text(encoding="utf-8"))
            ra[m["id"]] = {**m, "anh": str(f.with_suffix(".jpg"))}
    return ra


# ---------- so trùng ----------

def _tu(m: dict) -> set[str]:
    """Các tiếng trong tên món (giữ dấu: "bàn" khác "bẩn"), bỏ từ chung chung."""
    s = unicodedata.normalize("NFC", re.sub(r"\(.*?\)", " ", m["ten"]).lower())
    return set(re.findall(r"[^\W\d_]+", s)) - TU_CHUNG


def so(a: dict, b: dict) -> dict:
    """Độ giống của hai món: chữ (0–1), hình (0–1), cỡ (0–1, 1 = bằng nhau)."""
    if a["loai"] != b["loai"]:
        return {"chu": 0.0, "hinh": 0.0, "co": 0.0}
    ta, tb = _tu(a), _tu(b)
    chu = 2 * len(ta & tb) / (len(ta) + len(tb)) if ta and tb else 0.0
    ha, hb = a["hinh"], b["hinh"]
    if a["loai"] == "anh":
        ma, mb = sum(ha) / len(ha), sum(hb) / len(hb)
        tu = sum((x - ma) * (y - mb) for x, y in zip(ha, hb))
        mau = (sum((x - ma) ** 2 for x in ha) * sum((y - mb) ** 2 for y in hb)) ** .5
        return {"chu": round(chu, 2), "hinh": round(max(tu / mau, 0) if mau else 0.0, 3), "co": 1.0}
    hinh = 1 - sum(abs(x - y) for x, y in zip(ha, hb)) / 6  # ba biểu đồ, mỗi cái lệch tối đa 2
    ka, kb = (sorted(m["kich"][:2]) + [m["kich"][2]] for m in (a, b))
    co = 1.0
    for x, y in zip(ka, kb):
        co = min(co, (min(x, y) + .02) / (max(x, y) + .02))
    return {"chu": round(chu, 2), "hinh": round(hinh, 3), "co": round(co, 2)}


def muc(a: dict, b: dict, d: dict) -> str:
    if a["dau_ma"] == b["dau_ma"] or d["chu"] >= .6 and d["hinh"] >= .97 and d["co"] >= .9:
        return "giong_het"
    if d["chu"] >= .6 or d["hinh"] >= .94 and d["co"] >= .7 or d["chu"] >= .4 and d["hinh"] >= .9 and d["co"] >= .6:
        return "nghi"
    return "moi"


def kiem(src: Path, root: Path = ROOT) -> dict:
    """Tách, đo, so trùng mọi món của phòng src; ghi src/kho/{kho.json, <id>.jpg, so_sanh.jpg}."""
    out, dau = src / "kho", film_sets.source_hash(src)
    co_san = danh_muc(root)
    if out.is_dir():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    mon, hong = tach(src, root)
    with tempfile.TemporaryDirectory() as t:
        for m in mon:
            m["py"] = str(Path(t) / f"{m['id']}.py")
            Path(m["py"]).write_text(m["ma"], encoding="utf-8")
        do = _do(mon, out, root) if mon else {}
    ra = []
    for m in mon:
        m.pop("py")
        if "loi" in do[m["id"]]:
            hong.append({"id": m["id"], "ly_do": do[m["id"]]["loi"]})
            continue
        m.update(do[m["id"]])
        gan = []
        for b in [*co_san.values(), *ra]:  # so cả với món đứng trước trong cùng phòng
            d = so(m, b)
            gan.append({"id": b["id"], "ten": b["ten"], **d, "muc": muc(m, b, d)})
        hang = {"giong_het": 0, "nghi": 1, "moi": 2}
        gan.sort(key=lambda g: (hang[g["muc"]], -(g["chu"] + g["hinh"] + .5 * g["co"])))
        m["gan"], m["muc"] = gan[:3], gan[0]["muc"] if gan else "moi"
        ra.append(m)
    r = {"hash": dau, "mon": ra, "hong": hong}
    (out / "kho.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    _anh_so(ra, co_san, out)
    return r


def _anh_so(mon: list[dict], co_san: dict, out: Path) -> None:
    """Mỗi hàng: món mới | ba món gần nhất."""
    from PIL import Image, ImageDraw
    if not mon:
        return
    c, chu = 220, 34
    im = Image.new("RGB", (c * 4 + 18, (c + chu) * len(mon)), "white")
    ve, font = ImageDraw.Draw(im), _font(13)
    for i, m in enumerate(mon):
        y = i * (c + chu)
        o = [(out / f"{m['id']}.jpg", f"MỚI: {m['id']}", {"giong_het": "TRÙNG", "nghi": "NGHI TRÙNG", "moi": "không trùng"}[m["muc"]])]
        o += [(Path(co_san[g["id"]]["anh"]) if g["id"] in co_san else out / f"{g['id']}.jpg", g["id"], f"tên {g['chu']} · hình {g['hinh']} · cỡ {g['co']}") for g in m["gan"]]
        for k, (f, t1, t2) in enumerate(o):
            x = k * (c + 6)
            if f.is_file():
                im.paste(Image.open(f).convert("RGB").resize((c, c)), (x, y + chu))
            ve.text((x + 4, y + 1), t1, fill="black", font=font)
            ve.text((x + 4, y + 16), t2, fill="#b00020" if k == 0 and m["muc"] != "moi" else "#555555", font=font)
    im.save(out / "so_sanh.jpg", quality=86)


def _font(n: int):
    from PIL import ImageFont
    for f in ("C:/Windows/Fonts/segoeui.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(f, n)
        except OSError:
            pass
    return ImageFont.load_default()


def anh_danh_muc(out: Path, root: Path = ROOT) -> int:
    """Một tấm ảnh chứa mọi món đã có (kèm tên hàm), cho agent xem trước khi dựng. Trả số món."""
    from PIL import Image, ImageDraw
    ds = [m for m in danh_muc(root, do=False).values() if Path(m["anh"]).is_file()]
    if not ds:
        return 0
    c, cot = 150, 10
    im = Image.new("RGB", (cot * c, -(-len(ds) // cot) * (c + 18)), "white")
    ve, font = ImageDraw.Draw(im), _font(12)
    for i, m in enumerate(ds):
        x, y = i % cot * c, i // cot * (c + 18)
        im.paste(Image.open(m["anh"]).convert("RGB").resize((c - 4, c)), (x, y + 18))
        ve.text((x + 3, y + 1), m["id"], fill="black", font=font)
    im.save(out, quality=86)
    return len(ds)


# ---------- quyết định và cất ----------

def quyet(src: Path) -> list[dict]:
    """Số phận từng món: [{id, ten, luu, voi, ly_do, anh}]. Rỗng nếu chưa kiểm hoặc mã đã đổi sau lần kiểm."""
    try:
        r = json.loads((src / "kho" / "kho.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if r.get("hash") != film_sets.source_hash(src):
        return []
    try:
        chon = json.loads((src / "kho_chon.json").read_text(encoding="utf-8"))
        assert isinstance(chon, dict)
    except (OSError, ValueError, AssertionError):
        chon = {}
    ra = []
    for m in r["mon"]:
        c = chon.get(m["id"]) if isinstance(chon.get(m["id"]), dict) else {}
        k, ly, voi = c.get("chon"), str(c.get("ly_do") or "")[:200], m["gan"][0]["id"] if m["muc"] != "moi" else ""
        if m["muc"] == "giong_het":
            luu, ly = False, f"trùng với {voi}"
        elif k in ("trung", "rieng"):
            voi = str(c.get("voi") or voi)[:60] if k == "trung" else ""
            luu, ly = False, (f"trùng với {voi}" if k == "trung" else "đồ riêng của câu chuyện này") + (f": {ly}" if ly else "")
        elif m["muc"] == "nghi":
            luu = k == "moi" and bool(ly)
            ly = f"gần giống {voi} nhưng khác: {ly}" if luu else f"nghi trùng với {voi}, chưa ai xác nhận là khác"
        else:
            luu = True
        ra.append({"id": m["id"], "ten": m["ten"], "luu": luu, "voi": voi, "ly_do": ly, "anh": f"kho/{m['id']}.jpg"})
    return ra + [{"id": h["id"], "ten": h["id"], "luu": False, "voi": "", "ly_do": h["ly_do"], "anh": ""} for h in r["hong"]]


def cat(src: Path, project: str, root: Path = ROOT) -> list[str]:
    """Cất món mới vào kho; trả danh sách tên. Kiểm lại nếu mã hoặc kho đã đổi kể từ lần kiểm trước."""
    chua = not quyet(src)
    co = {f.stem for f in (root / "kho").glob("[a-z]*.json")}
    if not chua:  # phòng khác vừa cất thêm món sau lần kiểm: so lại cho chắc
        chua = any(f.stat().st_mtime > (src / "kho" / "kho.json").stat().st_mtime for f in (root / "kho").glob("[a-z]*.json"))
    if chua:
        kiem(src, root)
    mon = {m["id"]: m for m in json.loads((src / "kho" / "kho.json").read_text(encoding="utf-8"))["mon"]}
    co_ten = co | {m["id"] for m in _goc(root)}
    (root / "kho").mkdir(exist_ok=True)
    ra = []
    for q in quyet(src):
        if not q["luu"]:
            continue
        m, ten = mon[q["id"]], q["id"]
        if ten in co_ten:  # khác món nhưng trùng tên hàm: không bao giờ ghi đè
            print(f"## KHO bỏ {ten}: kho đã có món khác cùng tên", flush=True)
            continue
        (root / "kho" / f"{ten}.py").write_text(m["ma"], encoding="utf-8", newline="\n")
        shutil.copyfile(src / "kho" / f"{ten}.jpg", root / "kho" / f"{ten}.jpg")
        meta = {k: m[k] for k in ("id", "loai", "ten", "mo_ta", "goi", "them", "dau_ma", "kich", "tam_giac", "hinh")}
        (root / "kho" / f"{ten}.json").write_text(json.dumps({**meta, "nguon": src.name, "project": project, "ngay": time.strftime("%Y-%m-%d")}, ensure_ascii=False), encoding="utf-8", newline="\n")
        ra.append(ten)
    return ra


def tong_quan(root: Path = ROOT) -> dict:
    """Cho màn hình Kho: mọi món (bộ đồ nghề + đồ các video đã cất) và mọi phòng. Chỉ đọc file, không mở Blender."""
    ds, dung = danh_muc(root, do=False), {}
    for n in film_sets.sets(root):  # phòng nào đang đặt món nào
        ten = set()
        for f in (root / "sets" / n).glob("*.py"):
            try:
                ten |= {x.func.id for x in ast.walk(ast.parse(f.read_text(encoding="utf-8"))) if isinstance(x, ast.Call) and isinstance(x.func, ast.Name)}
            except (OSError, SyntaxError, UnicodeDecodeError):
                continue
        for t in ten & ds.keys():
            dung.setdefault(t, []).append(n)
    mon = [{"id": m["id"], "ten": m["ten"], "mo_ta": m["mo_ta"], "loai": m["loai"], "goi": m["goi"], "kich": m["kich"], "tam_giac": m["tam_giac"],
            "goc": "project" not in m, "nguon": m["nguon"] if "project" in m else "", "project": m.get("project", ""), "ngay": m.get("ngay", ""),
            "phong": dung.get(m["id"], []), "anh": Path(m["anh"]).is_file()} for m in ds.values()]
    phong = [{"id": n, "ten": c["title"], "mo_ta": c["about"], "san_sang": not film_sets.missing(n, root), "project": film_sets.owner(n, root),
              "kich": [round(b - a, 1) for a, b in zip(*c["bounds"])], "cho": len(c["spots"]), "do": sorted({s["name"] for s in c["solids"]}),
              "anh": (root / "sets" / n / "anh.jpg").is_file()} for n, c in film_sets.sets(root).items()]
    vai = [{"id": n, "ten": v["ten"], "mo_ta": v["mo_ta"], "kich": v["kich"], "tam_giac": v["tam_giac"], "soi_long": v.get("soi_long", 0), "nguon": v.get("nguon", ""),
            "project": v.get("project", ""), "ngay": v.get("ngay", ""), "goi": f'<NhanVat id="{n}" />', "anh": (root / "nhan_vat" / n / "anh.jpg").is_file()}
           for n, v in film_sets.nhan_vat(root).items()]
    return {"mon": mon, "phong": phong, "nhan_vat": vai}


def anh(loai: str, ten: str, root: Path = ROOT) -> Path | None:
    """File ảnh của một món (loai "mon"), phòng ("phong") hoặc nhân vật ("nhan_vat"); chỉ nhận tên có thật trong kho."""
    if not re.fullmatch(r"[a-z][a-z0-9_]{1,63}", ten):
        return None
    if loai == "phong":
        f = root / "sets" / ten / "anh.jpg"
    elif loai == "nhan_vat":
        f = root / "nhan_vat" / ten / "anh.jpg"
    elif loai == "mon":  # tra thẳng file: màn hình Kho xin vài chục ảnh một lúc
        f = root / "kho" / f"{ten}.jpg"
        f = f if f.is_file() else root / "kho" / "_goc" / f"{ten}.jpg"
    else:
        return None
    return f if f.is_file() else None


def api_text(root: Path = ROOT) -> str:
    """Phần danh mục kho trong SETS_API.md."""
    ds = [json.loads(f.read_text(encoding="utf-8")) for f in sorted((root / "kho").glob("[a-z]*.json"))]
    if not ds:
        return ""
    out = ["## kho_do (props built for earlier videos). In canh.py: `from kho_do import *`",
           "`ve_*` functions return a picture: `anh_ve(\"ten_vat_lieu\", ve_x())`, then use that material on tam()/tranh(hinh=...)."]
    return "\n".join(out + [f"- `{m['goi']}` — {m['mo_ta'] or m['ten']}" + ("" if m["loai"] == "anh" else " Size {:.2f} × {:.2f} × {:.2f} m.".format(*m["kich"]))
                            for m in ds]) + "\n"


def in_kiem(src: Path) -> None:
    r = kiem(src)
    for m in r["mon"]:
        g = m["gan"][0] if m["gan"] else None
        print({"giong_het": "TRÙNG      ", "nghi": "NGHI TRÙNG ", "moi": "mới        "}[m["muc"]] + m["id"]
              + (f"  ~ {g['id']} (tên {g['chu']}, hình {g['hinh']}, cỡ {g['co']})" if g else ""))
    for h in r["hong"]:
        print(f"không cất   {h['id']}: {h['ly_do']}")
    if r["mon"]:
        print(f"Ảnh so sánh: {(src / 'kho' / 'so_sanh.jpg').as_posix()}")
    print("Kết luận hiện tại:")
    for q in quyet(src):
        print(f"  {q['id']}: " + ("CẤT vào kho" if q["luu"] else "không cất") + (f" ({q['ly_do']})" if q["ly_do"] else ""))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    if a[:1] == ["kiem"] and len(a) == 2:
        in_kiem(Path(a[1]))
    elif a[:1] == ["cat"] and len(a) == 3:
        print("Đã cất: " + (", ".join(cat(Path(a[1]), a[2])) or "không có món mới"))
    else:
        for _m in danh_muc().values():
            print(f"{_m['id']:18} {_m['ten']}  [{_m.get('nguon', '')}]")
