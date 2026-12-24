"""Bối cảnh "bep_viet": dựng căn bếp (không người) rồi trả về. film/tools/xuat.py gọi build() ở bước "canh"."""
import bo_do
import bpy
import kitchen


def build():
    kitchen.build()
    for o in list(bo_do.COL.objects):  # chừa chỗ trống giữa bếp cho nhân vật đứng và máy quay
        x, y = o.location.x, o.location.y
        stool = o.name.startswith("Ghe_nhua_do") and ((abs(x) < 0.75 and 0.6 < y < 1.0) or (abs(x - 0.75) < 0.1 and y < -1.2))
        tray = o.name.startswith("Mam") or (y < -1.2 and o.name.startswith(("Bat", "Vien")) and 0.4 < x < 1.1)
        if stool or tray:
            bpy.data.objects.remove(o, do_unlink=True)
    k = bo_do.light("Key_nguoi", "AREA", (-0.75, -1.35, 1.75), 16, (1, 0.86, 0.70), (0.7, 0.7), (0.33, 0.50, 0.85))
    k.visible_camera = False
