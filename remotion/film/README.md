# Bối cảnh nướng sẵn cho renderer "film" (three.js Phim)

Blender dựng căn phòng một lần, nướng vân bề mặt và ánh sáng dội ra file; từ đó mọi shot render bằng three.js.

- `sets/<tên>/canh.py`: hàm `build()` dựng phòng trong Blender (mét, Z hướng lên, không có người). `set.json`: thông số.
  `nguon.txt` (nếu có): project đã dựng bối cảnh này; chỉ project đó được ghi đè.
- `tools/bo_do.py`: bộ đồ nghề dựng phòng (vật liệu, tường/cửa, ánh sáng, `xong()` tự tính `set.json`).
  `tools/ha_noi.py`: đồ đạc nhà Hà Nội ngày nay (salon gỗ, quạt cây, bàn thờ, xe máy, chuồng cọp…).
  `tools/ngo_pho.py`: phố và ngõ ngoài trời (nhà ống có mặt tiền, cửa hàng mở, mái bạt, biển hiệu, cột điện, cây, hàng rong).
- `tools/xem.py`: dựng thử + kiểm lỗi tự động + ảnh nháp. `tools/xuat.py`: gộp lưới, trải UV, nướng. Không gọi tay.
- `tools/khan.py`: mô phỏng vải khăn choàng cắt tóc trên người khối ngồi ghế thật của kho; kết quả ở `mac/khan_cat_toc/` (nhỏ, nằm trong git).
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

**Ngoài trời**: `ngoai_troi(...)` thay cho `phong(...)`, `nang(None, huong=...)`, tự quây kín bốn phía bằng `nha_ong(...)`; mẫu là `sets/ngo_pho_sang_som`.

Giới hạn: tối đa 5 đèn lớn; không có kính trong suốt, ảnh tự phát sáng; sàn là một mặt phẳng.
Trong `set.json`: `bounds`, `solids`, đèn, `probes` tính bằng mét; `cam` và `spots` tính bằng đơn vị robo (= mét × 3).

Bối cảnh nướng xong tự xuất hiện trong `agents/API3D.md` của project mới; không phải sửa code.

## Đồ cử động được trong phòng
Mặc định mọi đồ đứng yên vì đã nướng chung một lưới. Món kịch bản cần xoay/dời (ghế cắt tóc, ghế văn phòng) thì trong `canh.py`
bọc lệnh dựng: `with dong("ghe"): ghe_cat_toc(...)`. Bước nướng tách nó ra file riêng (`dong_ghe.*`), không để lại bóng của nó trên sàn;
bóng và ánh sáng dội lên món đó tính lúc render. Trong shot: `<FilmSet name="…" move={{ ghe: { rotz: deg } }} />`, người ngồi dùng cùng `rotz={deg}`.
Đồ cử động còn đổ được: `lean` (ngã sang bên) và `pitch` (chúi tới), vd. xe máy đổ dây chuyền trong cảnh rượt đuổi.

Bước `hop` (vài giây, không cần GPU) chia hình thật của từng món thành nhiều hộp nhỏ trong `hop.json`, để bước kiểm chồng hình biết
chỗ ngồi là khoảng trống. Bối cảnh nướng từ trước chỉ cần chạy thêm `build <tên> hop`.

Khăn choàng: `acc={{ barberCape: { on, color } }}` của Actor. Mô phỏng lại (đổi dáng tay, cỡ khăn trong `mac/khan_cat_toc/tu_the.json`):
`blender -b --factory-startup -P remotion/film/tools/khan.py -- tre_em 0.736 <thư mục mac/khan_cat_toc>` và `nguoi_lon 0.92` (~1 phút mỗi cỡ).

## Người trong phim

`story.json` có `"film_nguoi": "chat_lieu"` thì mọi `<Actor>` vẫn dáng Roblox nhưng áo quần là vải may, da mờ màu người, tóc từng sợi, màu dịu
(`src/three/lib/nguoi.tsx`). Runner tự ghi khoá này khi tạo video Phim mới; video cũ không có khoá thì giữ nhân vật nhựa cũ.
Muốn đổi một video: thêm hoặc xoá dòng đó rồi render lại. `ROBO_FILM_NGUOI=0` (kiểu cũ) hoặc `chat_lieu` ghi đè cho một lần chạy.
Đồ mặc thêm tự dựng đưa qua `body` / `hip` của Actor thì tự thành vải; trên đầu (`head`) thì bọc `<group userData={{ nguoiMac: "vai" }}>`.

## Nhân vật dựng riêng

`nhan_vat/<id>/` (nằm trong git, ~11 MB mỗi vai): lưới có xương (`*.gz`, `khung.json`), ảnh màu và vân (`*.avif`), lông từng sợi (`long.gz`),
`nhan_vat.json` (tên, mô tả, cỡ) và `anh.jpg` cho màn hình Kho. Trong shot: `<NhanVat id="meo_vo_si" t={t} at={[0, 0]} act={[…]} />` (`lib/nhanvat.tsx`),
cùng danh sách động tác với Actor. Renderer chỉ nạp vai nào có `"id"` viết thẳng trong shot hoặc cast. Pipeline không tự dựng nhân vật mới.

## Gương

`tam_guong(w, h, loc, rot, tron=False)` trong `bo_do.py`, đặt bên trong `khoi(...)`, tối đa 3 tấm mỗi phòng, không đặt trên đồ cử động. Lúc dựng, renderer vẽ
lại cả phòng và nhân vật soi qua mặt gương (chỉ trong vùng gương chiếm trên màn hình), nên ảnh trong gương đúng chuyển động, đúng độ nét. Gương không có trong
ánh sáng nướng; bụi và hơi nước không hiện trong gương. `set.json` có `mirrors`, dữ liệu nướng có thêm `guong.{v,i}.bin`.
Trong shot: `filmMirror(phòng, điểm)` cho biết khuôn mặt nằm ở đâu khi nhìn qua gương, dùng cho `focus` và `keep`.

## Máy quay và khung trống

`filmCam(phòng, [{ at, h, sit, rotz }], { from, keep })` trong `lib/film.tsx` tự tìm chỗ đặt máy: thấy trọn mặt, không ai che ai, ít trần và sàn trống nhất.
Phía được yêu cầu quá tệ thì tìm quanh phòng. Bước kiểm đo phần khung chỉ là trần + sàn trơn (`BARE` trong `scripts/robo_render.mjs`): trên 52% là lỗi nặng,
trên 45% là lỗi nhẹ (thành nặng nếu người lớn nhất cao dưới 42% khung); quá 60% thời gian shot không thấy mặt ai (kể cả trong gương) cũng là lỗi nặng; `wide: true` trong shot cho phép một cảnh rộng có chủ ý.

## Kho đồ dùng chung (`kho/`)
Món đồ agent tự dựng cho một phòng mới (phích nước, áo mưa, ảnh gia đình…) được tách ra thành file độc lập `kho/<tên>.py` + `.json` (số đo) + `.jpg`,
để phòng sau gọi lại bằng `from kho_do import *`. Việc cất chạy ở cuối bước nướng, tức là sau khi user đã duyệt phòng.

Chống trùng:
1. Agent được đưa ảnh `samples/kho_do.jpg` chụp mọi món đã có, và phải dùng lại thay vì dựng mới.
2. `python robo_runner/film_sets.py kho <sets/<tên>>` đo từng món rồi so với cả kho: tên gọi, mã nguồn, hình khối (không đổi khi xoay hay đổi màu), kích thước.
3. Giống hệt: không bao giờ cất. Nghi trùng: chỉ cất khi agent đã xem ảnh so sánh và ghi khác ở đâu (`kho_chon.json`). Còn lại: cất.
4. Màn hình duyệt cho user thấy món nào sẽ cất, món nào không và vì sao.

Phòng cũng được so: giống một phòng có sẵn từ 70% loại đồ trở lên thì agent phải dùng lại, hoặc ghi lý do vào `sets.json` (`different`).
Món đã cất không bao giờ bị sửa hay ghi đè, vì phòng cũ có thể đang gọi nó. Muốn khác thì cất thành món mới, tên khác.
Không tách được: đồ dùng toạ độ của riêng phòng đó, và vật liệu/vệt bẩn trên tường (chúng ở lại trong mã của phòng).
