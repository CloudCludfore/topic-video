# Chạy trong Blender (blender -b -P chunk_render.py -- <out> anim <res>): render một phần khung của project.
# Đọc build2.py của project (ROBO_BUILD2), chèn frame_start/frame_step trước lệnh render để tiến trình k/N
# render các khung 1+k, 1+k+N, ...; chỉ tiến trình 0 ghi scene2.blend (tránh nhiều tiến trình ghi cùng file).
import os

SAVE = "bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'scene2.blend'))"
RENDER = "bpy.ops.render.render(animation=True)"

path = os.environ["ROBO_BUILD2"]
k, n = (int(x) for x in os.environ["ROBO_CHUNK"].split("/"))
with open(path, encoding="utf-8") as f:
    src = f.read()
if src.count(SAVE) != 1 or src.count(RENDER) != 1:
    raise SystemExit("chunk_render: build2.py không đúng mẫu")
if k:
    src = src.replace(SAVE, "pass  # chunk_render: chỉ tiến trình 0 ghi scene2.blend")
src = src.replace(RENDER, f"bpy.context.scene.frame_start += {k}; bpy.context.scene.frame_step = {n}; {RENDER}")
exec(compile(src, path, "exec"), {"__file__": path, "__name__": "__main__"})
