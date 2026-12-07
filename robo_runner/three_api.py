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


def catalogue(lib: Path = LIB, renderer: str = "webgl") -> str:
    gpu = renderer == "webgpu"
    imports = ('"@robo3d", "react", "three", and for custom node materials "three/webgpu" and "three/tsl"' if gpu
               else '"@robo3d", "react" and "three"')
    out = [f"# @robo3d API (auto-extracted from remotion/src/three/lib). Import ONLY from {imports}.",
           "Coordinates are Blender-style via B(x, y, z): Z up, camera usually on the -Y side. Units: an adult is ~4.9 tall.",
           f"Renderer of this project: {'WebGPU' if gpu else 'WebGL'}."
           + (" The gpu.tsx blocks below (SkyDome, SunLight, Grass, LeafyTree) are available." if gpu
              else " Do NOT use gpu.tsx blocks (SkyDome, SunLight, Grass, LeafyTree): they only run on WebGPU."),
           ""]
    files = [lib / f for f in ORDER if (lib / f).is_file()]
    files += sorted(p for p in lib.glob("*.ts*") if p.name not in ORDER and p.name != "index.ts"
                    and (gpu or p.name != GPU_ONLY))
    for f in files:
        text = f.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        offsets = [0]
        for ln in lines:
            offsets.append(offsets[-1] + len(ln) + 1)
        items = []
        for m in EXPORT_RE.finditer(text):
            line_no = text.count("\n", 0, m.start())
            doc = _doc(lines, line_no)
            items.append(f"- `{_signature(text, m.start()).removeprefix('export ')}`" + (f" — {doc}" if doc else ""))
        if items:
            out += [f"## {f.name}" + (" (WebGPU only)" if f.name == GPU_ONLY else ""), *items, ""]
    return "\n".join(out)


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    print(catalogue())
