# Nâng hình ảnh RoBoVo: nâng three.js hay quay lại Blender?

Ngày 20/12/2026. Đề xuất để chọn hướng, chưa làm gì ngoài PR kiểm chất lượng (QC).

## Kết luận

Nên **giữ three.js (chế độ Điện ảnh) cho cả Shorts và video dài**, và nâng phần chuyển động + kiểm lỗi.
Quay lại Blender cải thiện ánh sáng nhưng **không tự hết lỗi xuyên vật thể hay cứng tay chân**, mà làm mỗi video chậm
đi nhiều lần.

## Hiện trạng

- Chế độ "three.js Điện ảnh" (Roblox cine) thật ra render bằng **WebGPU** (EngineGPU, look `cine`: AO, bloom, DOF, tone
  map phim), không phải WebGL cũ. WebGL chỉ còn cho project three.js đời đầu.
- Lỗi xuyên vật thể không do engine: agent cảnh tự gõ toạ độ người, đồ vật, đường đi. Không có va chạm vật lý ở cả
  three.js lẫn Blender. Bước kiểm chồng hình trước đây chỉ xem 3 khung mỗi shot (đầu, giữa, cuối), chỉ là gợi ý, và
  chế độ tự động bỏ qua nó.
- "Thô cứng" do lớp diễn xuất (`lib/motion.tsx`): tư thế ghép bằng sóng sin, chưa có bước chân bám sàn, chưa có động tác
  ngồi xuống / đứng dậy (ngồi là bật/tắt), ít chuyển động phụ (đầu, tay trễ nhịp theo thân). Theo ghi chép, bản Blender
  trước đây có diễn xuất tay nhiều hơn một chút, nhưng cũng không có va chạm.

## So sánh (số đo trong handoff.md, RTX 3080)

| | three.js Điện ảnh (WebGPU) | Blender (EEVEE/Cycles) |
|---|---|---|
| Render full Short 40 s | ~3,5 phút (đo 12/12; WebGL ~1,5 phút) | ~24 phút |
| Render full tập dài 3–4 phút | ~25–30 phút ước tính (0,23 s/khung) | ~2,5 giờ ước tính |
| Agent dựng cảnh (Short) | ~22–40 phút | ~1 giờ 26 phút |
| Ánh sáng | tốt (AO, bloom, DOF, nắng xuyên cửa sổ), kém Cycles một bậc | đẹp nhất (GI thật) |
| Kiểm lỗi tự động | có (bản PR này: cả video, mỗi 0,5 s) | chưa có |
| Lỗi xuyên vật / cứng | sửa được bằng lớp chuyển động chung | vẫn còn, cùng nguyên nhân |

Với nhịp 1 Short/ngày + 1 video dài/tuần, Blender làm video dài mất cả buổi tối cho riêng bước render, và mỗi lần sửa
một shot lại tốn thêm chừng ấy.

## Dựng thử bằng Blender (20/12)

`docs/blender_test/living_room.py` dựng lại cảnh mẫu `cine_sample/s02_roblox.tsx` (Tũn + Mẹ trên sofa, nắng sáng) bằng
Blender 5.3 / Cycles, dựng từ đầu vì bộ dựng Blender cũ (`robo-videos`: lib.py, build2.py, kit) không có trên GitHub.
Trên máy cloud 4 nhân CPU, không GPU: 128 mẫu, 720×1280 hoặc 1280×720 mất ~135 s mỗi khung, tức Short 40 s
(1200 khung) mất ~45 giờ. Trên RTX 3080 (`ROBO_BLENDER_GPU=1`) sẽ nhanh hơn nhiều nhưng chưa đo.
Hình: ánh sáng dội mềm và ấm hơn, bóng tiếp xúc tự nhiên; nhân vật và chuyển động thì không khác vì dùng cùng toạ độ.

## Lộ trình đề xuất (sau khi PR QC được duyệt)

1. ✓ (PR chuyển động) **Đường đi tự tránh vật** (ưu tiên cao nhất cho lỗi xuyên): bộ dựng sẵn (Cine sets) đã biết vị trí sofa, bàn, hàng
   rào, bụi cây. Thêm hàm `route(from, to)` tìm đường vòng quanh chúng, agent chỉ ghi điểm đầu và điểm cuối.
2. ✓ một phần (PR chuyển động: ngồi/đứng, quay mượt, dồn trọng tâm) **Diễn xuất mềm hơn**: động tác ngồi xuống / đứng dậy, chân bám sàn khi đi (không trượt), đầu và tay trễ nhịp nhẹ
   theo thân, dồn trọng tâm khi đứng nói. Một lần sửa trong `motion.tsx` là áp cho mọi video.
3. **Tay cầm đồ**: gắn đạo cụ vào tay có sẵn tư thế cầm (cốc, điện thoại, chậu hoa), để đồ không xuyên người/bàn.
4. **Ánh sáng ngoài trời**: bản ngoài trời (CineYard) còn bệt sữa, thiếu tương phản; chỉnh look cho gần bản trong nhà.
5. Chỉ xét lại Blender cho vài cảnh "đinh" (ví dụ cảnh mở video dài) nếu sau các bước trên vẫn thấy thiếu ánh sáng đẹp.

Mỗi bước nên kèm một video thử so sánh trước / sau trước khi gộp.
