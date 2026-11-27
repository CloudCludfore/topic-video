# Bàn giao — topic-video / robo

Sổ ghi việc của các phiên Claude Code. Mục mới nhất ở trên cùng.
Bản bàn giao Robo Studio GĐ1–5 cũ nằm trong thư mục ghi chú chung của phiên (`robo_studio_phase*_handover.md`).

---

## 2026-11-28 — Độ dài video tự do + chống "nội dung lặp lại" (commit `e2a42f2`)

Nhánh `feature/robo-shorts-formula`, ngay sau `92456ba`. Đã push lên origin ngày 2026-11-28 (chưa mở PR). Runner đã khởi động lại với code mới:
- `/health`: ok, proxy 200, không có job nào chạy.
- UI ở cổng 8000 đã phục vụ `robo.js` mới.

### Độ dài video
- Ô "Độ dài (giây)" nhận 15–300 s, mặc định 40 s. Tooltip ghi: "Mặc định 40 s; Shorts tối đa 180 s".
  - `app/static/robo.js`
  - `robo_runner/server.py`: `Field(default=40, ge=15, le=300)`
  - `pipeline.start()`: kiểm theo `scripttext.SEC_MIN/SEC_MAX`
- `robo_runner/scripttext.py`:
  - Bỏ khung cứng 25–70 s. `sec_range(target)` chấp nhận độ dài trong khoảng 0,7×–1,3× mục tiêu (cộng thêm 5 s).
  - `check(…, target)` nhận mục tiêu. CLI có tham số thứ 3 là số giây.
- `writer_script.md`: bỏ câu "không quá 60 s"; lệnh tự kiểm truyền `$seconds`.

### Chống bị coi là nội dung lặp khuôn / sản xuất hàng loạt (chính sách YouTube)
- **Bối cảnh (setting)**
  - Mỗi ý tưởng phải có `setting`, chọn trong `pipeline.SETTINGS`: nha, truong, xom, cho, cong_vien, giao_thong, thi_tran, thien_nhien, khac.
  - Các ý `neu_thi_sao` phải khác bối cảnh nhau.
  - Ý 1 không được trùng bối cảnh video gần nhất. `parse_ideas` chặn trường hợp này qua `avoid_setting=last_setting(project)`.
  - UI hiện badge bối cảnh. Khi chọn ý trùng bối cảnh video trước, `idea_warnings` sẽ cảnh báo.
  - `story.json` có thêm `setting`.
- **Câu kết:** `recent_endlines()` đưa câu cuối của 5 video gần nhất vào brief WRITER (`$endlines`). Thêm luật "NO HOUSE TEMPLATE": không câu cửa miệng, không câu chào kết cố định, không lặp cách khép vòng.
- **Vòng lặp:** luật LOOP giờ chỉ bắt buộc với kiểu kết `vong_lap` và `ket_mo`. Các kiểu kết khác giữ đúng kiểu của mình.
- **Tiêu đề / mô tả:** `recent_titles()` đưa 8 tiêu đề gần nhất vào brief PUBLISHER (`$previous_titles`), cấm lặp từ mở đầu, emoji và khuôn câu. Mô tả và câu hỏi cuối mô tả cũng phải đổi mỗi video.
- Câu mở "Thế giới ở chiều không gian này," vẫn giữ làm câu mở quen của series.

### Đã kiểm
- `PYTHONIOENCODING=utf-8 robo_runner/.venv/Scripts/python.exe robo_runner/test_pipeline.py`: OK 294 checks. Gồm các test về setting, avoid_setting, start từ chối 10 và 301, scripttext theo mục tiêu, và biến template.
- `node --check app/static/robo.js`: OK.

### Chưa kiểm
- Chưa chạy một video thật với brief mới (WRITER/PUBLISHER thật). Chưa xem UI mới trên trình duyệt.

### Việc tiếp
- Làm một video thử với brief mới.
- Mở PR vào main khi người dùng đồng ý.
- Giai đoạn 2–3 của plan nâng chất lượng kênh @RoBoVo.

---

## 2026-11-27 — Công thức Shorts GĐ1 (commit `92456ba`) và các việc trước đó

- `92456ba`:
  - Mặc định 40 s.
  - Ý tưởng "thế giới kỳ lạ" (`neu_thi_sao`, mở bằng "Thế giới ở chiều không gian này,").
  - Câu hook đầu, vòng lặp, khán giả gia đình (không gắn nhãn "cho trẻ em").
  - Chống trùng ý tưởng và kịch bản.
- `64de1e3`: nhạc Stable Audio Open chạy container GPU riêng, thêm README (đã merge vào main).
- `d4ab331`: thay F5-TTS bằng VieNeu (container `yt-translate-vieneu` dùng chung).
- MAX_AGENTS = 6.
- Đã làm video `video_20261127_1815` qua UI robo.
- Kênh @RoBoVo:
  - Đã chuyển các video game cũ sang Unlisted.
  - Đã xem Studio analytics. Video bối cảnh học sinh có nhiều lượt xem nhất, nên giữ hướng gia đình / trường học.
- Đã lập plan nâng chất lượng kênh gồm 3 giai đoạn.
