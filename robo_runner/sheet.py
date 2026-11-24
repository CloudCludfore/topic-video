"""Contact sheet: ghép ảnh test mới nhất của mọi shot vào state/<p>/sheet.jpg (shot lỗi dán nhãn đỏ)."""

from PIL import Image, ImageDraw

from projects import STATE_ROOT, ProjectError, detail, project_dir, state_dir


def make_sheet(p: str) -> dict:
    info = detail(p)
    d = project_dir(p)
    cells = []
    for s in info["shot_list"]:
        img = s.get("image")
        if not img:
            continue
        base = STATE_ROOT / p if img["root"] == "state" else d
        cells.append((s["shot"], base / img["path"], s.get("status") == "failed"))
    if not cells:
        raise ProjectError("Chưa có ảnh test nào")
    w, cols = 180, 8
    with Image.open(cells[0][1]) as first:
        h = round(first.height * w / first.width)
    rows = (len(cells) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w, rows * h), "black")
    draw = ImageDraw.Draw(sheet)
    for i, (name, path, failed) in enumerate(cells):
        x, y = i % cols * w, i // cols * h
        with Image.open(path) as im:
            sheet.paste(im.convert("RGB").resize((w, h)), (x, y))
        draw.rectangle((x, y, x + 34, y + 16), fill="red" if failed else "black")
        draw.text((x + 4, y + 2), name, fill="white")
    out = state_dir(p) / "sheet.jpg"
    sheet.save(out, quality=88)
    return {"path": "sheet.jpg", "mtime": out.stat().st_mtime, "count": len(cells)}
