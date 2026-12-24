# Bối cảnh nướng sẵn cho renderer "film" (three.js Phim)

Blender dựng căn phòng một lần, nướng vân bề mặt và ánh sáng dội ra file; từ đó mọi shot render bằng three.js.

- `sets/<tên>/canh.py`: hàm `build()` dựng phòng trong Blender (mét, Z hướng lên, không có người). `set.json`: thông số.
  `nguon.txt` (nếu có): project đã dựng bối cảnh này; chỉ project đó được ghi đè.
- `tools/bo_do.py`: bộ đồ nghề dựng phòng (vật liệu, tường/cửa, ánh sáng, `xong()` tự tính `set.json`).
  `tools/ha_noi.py`: đồ đạc nhà Hà Nội ngày nay (salon gỗ, quạt cây, bàn thờ, xe máy, chuồng cọp…).
- `tools/xem.py`: dựng thử + kiểm lỗi tự động + ảnh nháp. `tools/xuat.py`: gộp lưới, trải UV, nướng. Không gọi tay.
- `mau/`: ảnh căn bếp, mốc chất lượng để agent so.
- `data/`: kết quả nướng (~370 MB mỗi bối cảnh, KHÔNG vào git). Máy mới phải nướng lại.

```
python -m robo_runner.film_sets list
python -m robo_runner.film_sets build bep_viet              # đủ các bước, cần GPU và Blender 5.x
python -m robo_runner.film_sets build bep_viet lm probe     # chỉ đổi đèn: không cần nướng lại vân bề mặt
```

## Thêm một bối cảnh

Trong quy trình robo videos (chế độ Phim) việc này tự động: sau bước giọng, agent SETS đọc kịch bản, dùng lại bối cảnh có
sẵn hoặc dựng tối đa 2 phòng mới trong `<project>/sets/`, bạn xem ảnh rồi duyệt, runner chép vào đây và nướng.

Làm tay:

1. Tạo `sets/<tên mới>/canh.py` (a-z, 0-9, _). Mẫu cách viết: `robo_runner/templates/film_canh/canh_mau.py`.
   Kết thúc bằng `xong(...)` thì `set.json` tự sinh. Căn bếp `bep_viet` là bản viết tay cũ, có `set.json` riêng.
2. `python robo_runner/film_sets.py xem remotion/film/sets/<tên mới>` (~40 s): sửa hết dòng "! LỖI", xem `xem/sheet.jpg`.
3. `python -m robo_runner.film_sets build <tên mới>`, rồi render thử một shot có `<FilmSet name="<tên mới>" />`.

Giới hạn: chỉ phòng trong nhà; tối đa 5 đèn lớn; không có kính trong suốt, gương, ảnh tự phát sáng; sàn là một mặt phẳng.
Trong `set.json`: `bounds`, `solids`, đèn, `probes` tính bằng mét; `cam` và `spots` tính bằng đơn vị robo (= mét × 3).

Bối cảnh nướng xong tự xuất hiện trong `agents/API3D.md` của project mới; không phải sửa code.
