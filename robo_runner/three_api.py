"""Danh mục API của thư viện three.js "@robo3d" (remotion/src/three/lib) cho DIRECTOR / agent cảnh — tương tự KITS.md.

Trích từ mã nguồn: mỗi `export const X = (...)` / `export function X(` / `export type X = ...` cùng chú thích ngay trên.
"""

import re
from pathlib import Path

LIB = Path(__file__).resolve().parent.parent / "remotion" / "src" / "three" / "lib"
ORDER = ["shot.ts", "kit.tsx", "Roblox.tsx", "actor.tsx", "motion.tsx", "props.tsx", "sets.tsx"]
EXPORT_RE = re.compile(r"^export (?:const|function|type) (\w+)", re.M)
MAX_SIG = 360


def _doc(lines: list[str], i: int) -> str:
    """Chú thích (// … hoặc /** … */) ngay trên dòng i."""
    out = []
    j = i - 1
    while j >= 0 and lines[j].strip().startswith(("//", "*", "/**", "*/")):
        t = lines[j].strip().lstrip("/").lstrip("*").strip().rstrip("*/").strip()
        if t:
            out.append(t)
        j -= 1
    return " ".join(reversed(out))


def _signature(text: str, start: int) -> str:
    """Từ chữ 'export' tới hết tham số / định nghĩa kiểu (cân ngoặc), gọn về một dòng."""
    if m := re.compile(r"export type \w+ =\n((?: +\|.*\n?)+)").match(text, start):  # kiểu gộp viết nhiều dòng (Act): lấy đủ các nhánh
        return " ".join(re.sub(r"//.*", "", m.group(0)).split()).rstrip(";")
    depth, k, seen = 0, start, False
    while k < len(text):
        ch = text[k]
        if ch in "({[":
            depth += 1
            seen = True
        elif ch in ")}]":
            depth -= 1
        if seen and depth == 0 and ch in ")}]":
            k += 1
            break
        if not seen and ch in ";\n" and k > start + 8:
            break
        k += 1
    sig = " ".join(text[start:k].split())
    return sig if len(sig) <= MAX_SIG else sig[:MAX_SIG] + " …"


GPU_ONLY = "gpu.tsx"  # khối chỉ chạy trên engine WebGPU
FILM_ONLY = "film.tsx"  # khối chỉ chạy trên renderer "film" (bối cảnh nướng sẵn, đèn diện tích)
VAI = "nhanvat.tsx"  # nhân vật dựng riêng trong kho, chỉ renderer "film"
WEAR = "wear.tsx"  # phần trong của Actor (khăn mô phỏng vải), shot không gọi thẳng
CINE_DIR = "cine"  # lib/cine: thư viện của chế độ "three.js Điện ảnh" (renderer "cine"), chỉ liệt kê cho renderer đó
CINE_ORDER = ["rooms.tsx", "character.tsx", "fx.tsx", "camera.ts", "style.ts", "materials.ts", "shapes.tsx"]
# khối @robo3d cơ bản vẫn hữu ích trong chế độ cine (tọa độ/keys, act của nhân vật, đạo cụ, khối WebGPU ngoài trời)
CINE_BASE = ["shot.ts", "kit.tsx", "motion.tsx", "actor.tsx", "props.tsx", GPU_ONLY]


def _section(f: Path, title: str, chi: tuple[str, ...] = ()) -> list[str]:
    text = f.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    items = []
    for m in EXPORT_RE.finditer(text):
        if chi and m.group(1) not in chi:
            continue
        doc = _doc(lines, text.count("\n", 0, m.start()))
        items.append(f"- `{_signature(text, m.start()).removeprefix('export ')}`" + (f" — {doc}" if doc else ""))
    return [f"## {title}", *items, ""] if items else []


def _cine_files(lib: Path) -> list[Path]:
    """lib/cine/*.ts(x): thứ tự ưu tiên trước, file mới (agent khác thêm sau) tự xuất hiện ở cuối."""
    d = lib / CINE_DIR
    files = [d / f for f in CINE_ORDER if (d / f).is_file()]
    return files + sorted(p for p in d.glob("*.ts*") if p.name not in CINE_ORDER and p.name != "index.ts")


def catalogue(lib: Path = LIB, renderer: str = "webgl") -> str:
    cine = renderer == "cine"
    film = renderer == "film"
    gpu = renderer in ("webgpu", "cine")
    imports = ('"@robo3d", "react", "three", and for custom node materials "three/webgpu" and "three/tsl"' if gpu
               else '"@robo3d", "react" and "three"')
    out = [f"# @robo3d API (auto-extracted from remotion/src/three/lib). Import ONLY from {imports}.",
           "Coordinates are Blender-style via B(x, y, z): Z up, camera usually on the -Y side. Units: an adult is ~4.9 tall.",
           f"Renderer of this project: {'WebGPU + cinematic grade (cine)' if cine else 'WebGPU' if gpu else 'film (WebGL, many passes per frame, baked sets)' if film else 'WebGL'}."
           + (" The gpu.tsx blocks below (SkyDome, SunLight, Grass, LeafyTree) are available." if gpu
              else " Do NOT use gpu.tsx blocks (SkyDome, SunLight, Grass, LeafyTree): they only run on WebGPU."),
           ""]
    if film:
        import film_sets
        out += [*film_sets.catalogue(), ""]
        out += _section(lib / FILM_ONLY, f"{FILM_ONLY} (film only)")
        if film_sets.nhan_vat():
            out += _section(lib / VAI, f"{VAI} (film only)", ("NhanVatProps", "NhanVat"))
        out += _section(lib / CINE_DIR / "camera.ts", "cine/camera.ts (camera helpers; put the returned Cam in `cam:`)")
    if cine:
        out += ["# PART 1 — cinematic library (lib/cine, exported by \"@robo3d\"). USE THESE FIRST:",
                "sets (CineLivingRoom + its CINE_LIVING layout), CineActor style=\"roblox\" for every character, effects "
                "sharing the global WIND, camera helpers that return a Cam (put it in `cam:`).", ""]
        for f in _cine_files(lib):
            out += _section(f, f"cine/{f.name}")
        out += ["# PART 2 — base @robo3d blocks still useful in cine (timing/keys, acts, props, outdoor WebGPU blocks).",
                "Prefer the cine version when both exist (CineActor over Actor, CineLivingRoom over Room/Nha).", ""]
        files = [lib / f for f in CINE_BASE if (lib / f).is_file()]
    else:
        files = [lib / f for f in ORDER if (lib / f).is_file()]
        files += sorted(p for p in lib.glob("*.ts*") if p.name not in ORDER and p.name != "index.ts"
                        and p.name not in (FILM_ONLY, WEAR, VAI)
                        and (gpu or p.name != GPU_ONLY))
    for f in files:
        out += _section(f, f.name + (" (WebGPU only)" if f.name == GPU_ONLY else ""))
    return "\n".join(out)


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    print(catalogue())
