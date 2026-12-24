# Bàn giao — topic-video / robo

Sổ ghi việc của các phiên Claude Code. Mục mới nhất ở trên cùng.
Bản bàn giao Robo Studio GĐ1–5 cũ nằm trong thư mục ghi chú chung của phiên (`robo_studio_phase*_handover.md`).

---

## 2026-12-24 — Gương thật + bớt khung trống cho chế độ Phim
- Gương: `tam_guong` (bo_do.py) → `guong.{v,i}.bin` → `renderer.ts` vẽ phòng và nhân vật soi qua gương. Chỉ phòng có gương mới phải nướng lại. `ban_guong_cat_toc` trong kho đã đổi sang gương thật, `ve_guong` (tranh giả gương) đã bỏ; bản cũ ở `output/robo/lan_dau_tu_di_cat_toc/truoc_guong/`.
- Khung hình: `filmCam` tự tìm góc máy; QC có thêm "khung trống" (nặng: > 52%, hoặc > 45% mà người lớn nhất cao dưới 42% khung) và "khung hơi trống" (nhẹ: > 45%). Shot nào cũng phải thấy mặt: "không thấy mặt" (nặng), "ít thấy mặt" (nhẹ).
- Quy trình tự chạy: shot không biên dịch được thì giao lại agent kèm lỗi, không dừng ở bước duyệt nữa (`_to_fix`). Nút "Giao agent sửa lỗi QC" trên web trước bị 404, đã sửa (`app/robo.py`).
- Chạy lại `lan_dau_tu_di_cat_toc` trên web từ bước đạo diễn, không sửa tay shot nào: khung trống nhiều nhất 46% (bản 2: 60%), render full 7,5 phút (bản 2: 6,9; góc máy khác nhau nên chỉ so được cả video). QC cuối còn 1 lỗi nặng: khung đầu s01 đầu Tí sát mép trái và tay che một phần; 11 lỗi nhẹ, phần lớn là ghế che người. Giữa chừng Claude có dừng render full, thêm luật khung trống mới rồi cho kiểm lại từ bước test (đặt lại trạng thái trong `pipeline.json`). Bản 2 cất ở `output/robo/lan_dau_tu_di_cat_toc/ban_2/`.
- Giới hạn: khung dọc không đủ chỗ cho hai người cùng bóng trong gương; shot soi gương nên có một nhân vật chính.
- Bước kiểm: mặt thấy trong gương được tính là thấy; trong phòng nướng sẵn, hai người lệch lớp trước–sau chỉ bị báo khi chồng trên 60% (trước 30%).
- Hướng dẫn agent: `sets_film.md`, `skills_three_film.md`, khối Phim trong `pipeline.py`, danh sách "Mirrors" trong API3D.md.

## 2026-12-24 — Kho đồ dùng chung + chống trùng cho bước dựng bối cảnh
- `robo_runner/film_kho.py` (tách món, so trùng, cất), `remotion/film/tools/{do_mon,kho_do}.py`, kho ở `remotion/film/kho/` (đang có 12 món từ phòng khách). Chi tiết: `remotion/film/README.md`.
- `film_sets.plan` chặn phòng mới giống phòng cũ ≥ 70% loại đồ nếu không nêu lý do; bước nướng gọi `build-many … --kho <project>` để cất đồ; màn duyệt hiện danh sách.
- Agent SETS chạy bằng Gemini (agy) trước đây luôn hỏng vì không được đọc bộ đồ nghề ngoài project; nay có quyền chỉ đọc cho đúng chỗ đó (`AGENT_AGY_ALLOW`).
- Số điện thoại trên tem/biển luôn viết `xxx-xxx` (đã sửa phòng khách và nướng lại).
- Màn hình **Kho** (nút cạnh Series trong Robo Videos, chỉ xem): `GET /kho`, `GET /kho/{mon|phong}/{tên}.jpg`, `film_kho.tong_quan`, `paintKho` trong `robo.js`. Cần khởi động lại runner mới có dữ liệu.
- Thử Gemini 4 Neon (xhigh, qua agy) dựng `quan_ca_phe_tap_the`: 1 lượt ~23 phút, 3 vòng tự sửa, 0 lỗi ở bản cuối, nướng ~6,5 phút. So sánh: `robo-videos/ca_phe_neon_thu/so_sanh_boi_canh.jpg`, `thu_ca_phe.mp4`. Đã cài vào `film/sets`; kho thêm 21 món.
- `film_kho.tach` đi theo cả vật liệu gom trong hàm riêng (`vat_lieu_quan()`), tạo trong vòng lặp hay tên ghép chuỗi; món dựng theo toạ độ của phòng (không quanh gốc) thì không cất.
- Chạy thử trọn một video chế độ Phim, kịch bản → mp4, không sửa nội dung bằng tay: `robo-videos/lan_dau_tu_di_cat_toc` (32,6 s, bối cảnh mới `hieu_cat_toc_dau_ngo`). Mọi agent chạy Opus 5.5, không lần nào sang Gemini. Khoảng 1 giờ 55 phút: bối cảnh 44, nướng 6,5, đạo diễn 9, cảnh 21 + vòng sửa QC 21, render 7. Agent SETS bị ngắt trước bước chọn đồ cho kho (do tiến trình thử của Claude thoát), nên không có `kho_chon.json`; bước nướng vẫn tự cất 12 món "mới" theo máy so, chưa ai xem lại (kho giờ 45 món).
- Lỗi quy trình lộ ra ở lượt đó. ĐÃ sửa: (1) đồ nướng đứng yên nên `Ti` xoay mà ghế không xoay: nay có `with dong("ghe")` trong `canh.py` + `<FilmSet move={{ ghe: { rotz } }} />` (lưới, vân riêng, sáng dội từ lưới điểm đo); (2) hộp va chạm bọc cả người ngồi làm QC báo nhầm: nay bước nướng `hop` cho mỗi món nhiều hộp sát hình; (3) QC không thấy tay/chân xuyên áo: thêm hai loại nặng "lòi khỏi áo", "đồ xuyên người ngồi" (`pierced()` trong `Engine.tsx`). (4) gương mờ, không phản chiếu và (5) khung trống: sửa sau, xem mục "Gương thật + bớt khung trống".
- Khăn choàng cắt tóc là đồ mặc mô phỏng vải (`tools/khan.py` → `mac/khan_cat_toc/`, `lib/wear.tsx`, `acc.barberCape`), chỉ chạy ở renderer film và khi nhân vật ngồi. `canh.py` của tiệm cắt tóc do Claude sửa tay một dòng (bọc ghế bằng `dong`), rồi nướng lại.
- Kiểm trên shot cũ của video cắt tóc: báo nhầm ở s02 hết, bắt đúng 9 shot lỗi; 7 chỗ ngồi của 4 bối cảnh không báo nhầm.
- Chạy lại video đó từ bước đạo diễn (kịch bản, giọng, phòng giữ nguyên), không sửa tay shot nào: khoảng 43 phút, vòng sửa QC 4 phút (trước 21), 0 lỗi nặng, 2 nhẹ. Bản cũ cất ở `output/robo/lan_dau_tu_di_cat_toc/ban_1/`. Còn thấy: tay/người bác Sáu chạm vào khăn ở vài shot (QC chưa kiểm người này với khăn của người kia), khăn bay sát ống kính ~0,3 s lúc tung.
- test_pipeline: 589 kiểm tra OK. Agent thật chưa tự viết `kho_chon.json` lần nào (quán cà phê của Gemini Neon do Claude chọn hộ).

## 2026-12-24 — Bước "Dựng bối cảnh" cho chế độ Phim (Hà Nội ngày nay)
- Quy trình `three_film` có thêm ba bước sau giọng: `sets` (agent SETS, Opus 5.5 qua cliproxy, đọc kịch bản → `sets.json`, dùng lại kho hoặc dựng tối đa 2 phòng mới trong `<project>/sets/<tên>/canh.py`), `approve_sets` (user xem ảnh: Duyệt / Giao agent sửa kèm góp ý / Bỏ), `bake` (chép vào `remotion/film/sets/`, nướng ~5 phút). Không cần phòng mới thì đi thẳng tới DIRECTOR. Engine khác không thấy các bước này.
- Mã: `pipeline.py` (`_run_sets`, `_accept_sets`, `approve_sets`, `revise_sets`, `_run_bake`, `_sets_block`), `jobs.start_bake`, `film_sets.py` (`xem`, `plan`, `install`, `api_text`), brief `templates/sets_film.md`, mẫu `templates/film_canh/canh_mau.py`, đồ nghề `remotion/film/tools/{bo_do,ha_noi,xem}.py`. Căn bếp dùng chung `bo_do.py`, hình học/vật liệu/đèn trùng khít bản cũ.
- Ảnh nháp chỉ có giá trị với đúng bản mã đã render (hash). Lỗi kiểm tự động (người đâm vào đồ, đồ lơ lửng, sàn không phẳng, quá 5 đèn lớn, lọt khoảng trống…) thì tự giao lại agent tối đa 2 lần rồi mới dừng.
- Đã chạy thật: project `phong_khach_hn_thu`. Agent dựng 13,5 phút + một vòng sửa theo góp ý; nướng ra `phong_khach_nha_ong` (295 MB); clip thử 3 shot 8 s `thu_phong_khach.mp4` (241 khung, 2 phút, three.js).
- Chưa làm: chạy trọn WRITER → DIRECTOR → agent cảnh → mp4 với bước này. Chỉ phòng trong nhà; chưa có kính trong suốt, ngoài trời. Phải khởi động lại runner (`robo_runner/start.ps1`) và app web để nhận code mới.

## 2026-12-24 — Renderer mới "three.js Phim" (`renderer: "film"`)
- Lựa chọn thứ tư ở form (`three_film`). Blender dựng và nướng sẵn bối cảnh một lần, mọi shot render bằng three.js: bóng mềm, ánh sáng dội, xoá phông, nhoè chuyển động, màu AgX. Agent vẫn viết `three/sNN.tsx` với `<Actor>` như cũ, chỉ thêm `<FilmSet name="bep_viet" keyAt={…} />`.
- Mã: `remotion/src/three/film/` (shader, chụp cảnh React, render), `EngineFilm.tsx`, `lib/film.tsx` (FilmSet, FilmArea, filmSpot), `remotion/film/` (nguồn bối cảnh + công cụ nướng, README có cách thêm bối cảnh), `robo_runner/film_sets.py`, `templates/skills_three_film.md`, `templates/three/film_sample/`.
- Dữ liệu nướng `remotion/film/data/` (~370 MB) KHÔNG vào git. Máy mới: `python -m robo_runner.film_sets build bep_viet` (~6 phút, cần Blender 5.x + GPU). Chưa nướng thì form báo lỗi kèm lệnh này.
- `robo_render.mjs` mở một cổng 127.0.0.1 cho trang lấy dữ liệu; đường dẫn đổi "." thành "~" vì IDM bắt các file .bin. Biến môi trường: `ROBO_FILM_SPP` (số lượt vẽ mỗi khung, mặc định 64 test / 128 full), `ROBO_FILM_DEBUG` 1–6 (xem riêng từng lớp ánh sáng), `ROBO_FILM_CONCURRENCY` (mặc định 1).
- Đã chạy: project `bep_viet_film_thu` (3 shot, 9 s, 720×1280) qua `jobs.start_qc` + `start_full`: 271 khung trong 132 s (RTX 3080). Cùng một shot bếp: Blender Cycles 7,8 s/khung, three.js 0,64 s/khung, hình lệch trung bình ~3/255 (`thu_dien_anh_threejs/so_sanh.mp4`).
- Engine cũ không đổi: cine và webgpu trùng từng điểm ảnh với mã trước khi sửa; webgl lệch đúng bằng nhiễu giữa hai lần chạy của mã cũ.
- Test: test_pipeline 537, test_motion 149, tsc sạch. test_youtube chưa chạy (Python trên máy thiếu `imageio_ffmpeg`).
- test_pipeline thỉnh thoảng hỏng rồi chạy lại thì đạt: `ConnectionAbortedError` (mã cũ cũng bị) và "ideas -> pick waiting" (có vẻ do `_accept_ideas` so giờ sửa file với `time.time()`, hai mốc chỉ cách nhau vài ms trong test).
- Chưa làm: chạy trọn quy trình với agent thật (WRITER → DIRECTOR → agent cảnh) ở chế độ này; mới có một bối cảnh (bếp). Nơi khác dựng bằng khối nên đơn giản hơn hẳn. Phải khởi động lại runner để nhận code mới.

## 2026-12-20 — Gộp PR #2 + PR #4 của `phamtitans/topic-video` vào máy; chế độ kịch bản đối thoại
- Repo chính là `CloudCludfore/topic-video` (`origin`), mọi việc làm ở đây. `phamtitans/topic-video` là fork (tách từ `ffc770e`): KHÔNG push hay sửa gì ở đó. Gộp `main` `6b94911` vào nhánh `feature/robo-long-dialogue`, CHƯA push.
- Xung đột (giữ cả hai phía): `robo_render.mjs` (cineLook + mode qc), `cine/character_roblox.tsx` và `lib/motion.tsx` (động tác v2 + ngồi/đứng, talking/seated), `handoff.md`.
- Chế độ đối thoại: tuỳ chọn "Kịch bản tình huống đối thoại" trong form (nhiều giọng, dòng `[NHÂN_VẬT] câu`), brief ý tưởng riêng `writer_ideas_long.md`, phụ đề tô màu theo nhân vật, `restart: unless-stopped` cho container app.
- Test sau gộp: test_pipeline 527, test_youtube 125, test_motion 149 kiểm tra đạt; tsc sạch; `node --check` robo.js + robo_render.mjs ok. CHƯA render thật / chạy QC thật trên máy này. Phải khởi động lại runner để nhận code mới.

## 2026-12-20 — Chuyển động mềm hơn + đi vòng đồ vật (nhánh `feature/chuyen-dong-mem`); thử Blender trên máy cloud
- `lib/motion.tsx`: `route(a, b, avoid, pad)` (đồ thị nhìn thấy + Dijkstra, bỏ vật chứa điểm đầu/cuối, cache), walk
  `{avoid, pad}` tự vòng + bo góc; hướng mặt khi đi nhìn trước 0,6 (cua mượt); quay về hướng đi 0,22–0,55 s theo góc;
  chồm/ngả khi bắt đầu/dừng đi; turn: đầu quay trước thân; talk: dồn trọng tâm nhẹ; act `sitDown {seat, back}` /
  `standUp {back}` (lift giữa sàn và ghế theo `seatDrop` của từng kiểu nhân vật, chân gập, cúi lấy đà); `perform`
  nhận `sit`, `seatDrop`, trả `seated` (Actor/CineActor dùng cho cờ sit của bước kiểm chồng hình).
- `solids` cho CINE_LIVING / CINE_BEDROOM / CINE_KITCHEN / CINE_CLASSROOM / CINE_YARD (hộp/tròn trên sàn, lấy từ hằng số bộ dựng).
- brief_common "Quality rules": walk dùng `avoid: CINE_<SET>.solids`, ngồi/đứng trong shot bằng sitDown/standUp.
- `remotion/scripts/test_motion.mjs` (node, không cần trình duyệt): 149 kiểm tra. tsc sạch, test_pipeline 491 OK.
- Thử Blender: `docs/blender_test/living_room.py` (bpy 5.3.1, Cycles CPU 4 nhân): ~135 s/khung ở 128 mẫu.

## 2026-12-20 — QC trước render full, luật chất lượng chung, thumbnail theo khổ (nhánh `feature/qc-chat-luong`)
- Vì sao: video dài "Chậu hoa nhà bà Tư" mở 15 s chưa rõ sự kiện, cắt đầu, hàng rào/bụi che người nói, thumbnail 9:16
  cho video 16:9. Bước kiểm bố cục/chồng hình đã có nhưng chỉ chạy ở 3 khung mỗi shot, chỉ là gợi ý, auto bỏ qua.
- `robo_render.mjs qc <res%> [--every N] --out <dir>`: chạy Checker + framing trên mọi shot mỗi N khung (mặc định 15,
  `ROBO_QC_EVERY`), độ phân giải `ROBO_QC_RES` (25 %), ảnh bỏ đi; gom theo shot, xếp loại nặng (xuyên người/vật,
  camera trong vật, khung bị che, cắt đầu, che người đang nói, 3 giây đầu) / nhẹ; ghi `state/<p>/qc/qc.json`.
- Engine.tsx framing: người đang nói (`perform().talking` → `userData.robo.talk` ở Actor/CineActor) dùng ngưỡng che
  chặt hơn; cận mặt cắt quá 30 % đầu cũng báo; t < 3 s mà nhân vật chính thấp hơn 25 % khung (hoặc không thấy ai) báo
  "mở đầu". Lưới tia "khung bị che" đặt `far = 1.6` (nhanh hơn, kết quả như cũ).
- Pipeline (chỉ engine three): bước test xong thì chạy job `qc` trong cùng bước, rồi sheet. Auto ở cổng duyệt hình:
  lỗi nặng → chèn mục `QC FIX` (giữa `<!-- QC_FIX:BEGIN/END -->`) ngay sau tiêu đề brief của agent có shot lỗi, chạy
  lại đúng agent đó (`qc_fix` cho phép chạy dù đủ file), test + QC lại; hết `ROBO_QC_FIX_ROUNDS` (1) vòng thì chạy tiếp
  và ghi cảnh báo. Tay: nút "Giao agent sửa lỗi QC" (`POST /pipeline/qc_fix`). `ROBO_QC=0` tắt hẳn. QC hỏng không chặn.
- Luật chung: mục "Quality rules" trong `templates/three/brief_common.md` (DIRECTOR chép nguyên), hook 3 s + người nói
  không bị che trong director_three.md, tập dài: câu 1 nêu sự kiện chính, shot 1 trung cảnh, chừa khoảng trên đầu.
- Thumbnail: `publish.thumb_shape` (story.json length long → 16:9), thumbgen.py nhận khổ, UI prompt/badge theo khổ.
- So sánh three.js / Blender: `docs/nang_cap_hinh_anh.md` (đề xuất giữ three.js, nâng lớp chuyển động).
- Test 491 OK (chạy trên Linux với shim `taskkill`); tsc sạch. CHƯA chạy QC trên máy thật: thời gian QC tập dài chưa đo.
- Lưu ý: GitHub `main` dừng ở 12/12; bản đang chạy trên máy (có tải lên YouTube) mới hơn → gộp cẩn thận.

## 2026-12-19 — Đăng video robo thẳng lên YouTube (tab Đăng, mục 4)
- `app/youtube.py` (chạy trong container, không cần khởi động lại runner): OAuth web một lần (state + PKCE trong cookie HttpOnly), refresh token ở `output/youtube/token.json`; `videos.insert` resumable, chờ YouTube xử lý xong rồi `thumbnails.set` (Shorts bắt buộc thứ tự này); hẹn giờ = private + `publishAt`. Mặc định riêng tư.
- Trạng thái ở `output/robo/<p>/youtube.json`, có phiên upload nên app khởi động lại thì gửi tiếp, không tạo video trùng; đăng lần hai phải xác nhận.
- Cài Google Cloud: `docs/youtube-upload.md`. Cần `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET` trong `.env` rồi `docker compose up -d app`.
- Test: `tests/test_youtube.py` (Google giả lập, 125 kiểm tra). Google Cloud: project `robo-youtube-518123` (In production), client "topic-video web", khoá đã ở `.env`, trang `app/static/privacy.html` cho Branding. Đã kết nối kênh (làm mới token được); CHƯA đăng thử thật. Chưa tự làm: bình luận ghim, playlist.

## 2026-12-18 — Sửa chữ nổi (PopText/Label) bị cắt mép
- Lỗi: `textTexture` vẽ cỡ chữ cố định, căn giữa trong canvas 512 px → câu dài bị xén hai đầu (video_20261218_1910 s16 "5 PHÚT NỮA!").
- `lib/kit.tsx` `fitText`: đo chữ + viền, tự thu nhỏ cho vừa canvas (lề 4 %); chữ vốn đã vừa thì giữ nguyên cỡ.
- `lib/props.tsx` `PopText`: nếu mép chữ tràn khỏi khung hình thì tự dịch vào trong (vùng an toàn 92 %), thu nhỏ khi quá rộng; tâm chữ nằm ngoài khung thì để yên.
- Render thử s06, s16 đạt; tsc sạch; 486 test OK (một lượt đầu trượt ở "ideas -> pick waiting", hai lượt sau không lặp lại). Video cũ chưa render lại.

## 2026-12-12 — Nước điện ảnh + DOF + bờ hồ (agent CINE_LAKE); sự cố ổ C/Docker
- `lib/cine/water.tsx` `CineWater`: reflector phẳng (TSL `reflector()`, render mới mỗi khung), fresnel Schlick, màu theo độ sâu, gợn sóng normal + dải chi tiết, lấp lánh, bọt mép, vòng gợn, caustics sin; nhìn xuyên bằng alpha (bỏ viewportSharedTexture vì treo render). `quality=0` tắt reflector.
- DOF: `Cam.focus`/`aperture` (shot.ts) → `camera.userData.roboDof` → EngineGPU dựng pipeline DOF riêng chỉ khi có focus (blur theo depth tự viết, không halo). Lý do DOF cũ ra một màu: DepthOfFieldNode lấy kích thước từ texture 1×1 ở khung đầu.
- `lib/cine/lake.tsx` `CineLakeside`, `CINE_LAKE`, `FishingRod`. Mẫu: `robo_runner/templates/three/cine_sample/s03_lake.tsx`. 181 khung = 44 s (0,24 s/khung). Shot không có focus giữ nguyên md5.
- Còn yếu: hình hơi bệt sữa/thiếu tương phản, mặt nước không nhấp nhô hình học, đáy không bị khúc xạ lệch, caustics/tia sáng khó thấy ở cự ly xa; còn prop `dbg` và `void R; void sin;` trong lake.tsx.
- Sự cố: ổ C đầy (0 GB) vì 139 profile Chrome (~5 GB) do agent CLIProxy render thử để lại (TEMP mặc định ở C) → Docker (ổ WSL ở C) treo → CLIProxy treo. Đã xoá profile cũ, khởi động lại Docker; script agent (`scratchpad/cine_agent.sh`) giờ đặt TEMP ở `E:/Projects/robo-videos/.tmp/agent_<tên>` và dọn khi xong. `~/.claude/projects` chiếm 4,8 GB trên C.

## 2026-12-12 — CINE_FRAMING: bố cục khung hình cho agent cảnh cine
- `lib/cine/camera.ts`: `groupSide` (chọn góc camera để 2–4 người không che nhau), `frameGroup` (vừa cả nhóm, mắt ở 1/3 trên, `maxDist` mở lens khi sát tường), `safeCam` (dưới trần, trong tường, tránh vật/người).
- `Engine.tsx` `framing()`: khi render thử in `ROBO_FRAME sNN t=…` (đầu bị cắt, bị che, hai người chồng nhau trên màn hình, nhân vật chính quá nhỏ, sát mép), mỗi dòng kèm cách sửa; `robo_render.mjs` in thành `! bố cục …`.
- Hướng dẫn: skills_three_cine.md, three/brief_common.md, director_three.md, `_cine_block` (pipeline.py) bắt dùng frame/frameGroup/twoShot + safeCam và sửa hết cảnh báo bố cục. Test 486 OK, tsc sạch.
- Trước/sau: `E:/Projects/robo-videos/cine_frame_t/agents/out_frame/montage_before_after.jpg` (s01, s10, s11, s12). Hồi quy: cine_reg s01 ở 50 % có md5 giống hệt bản gốc (19a99c10…).

## 2026-12-12 — Mode "three.js Điện ảnh" hoàn chỉnh + Short thật đầu tiên
- Gộp vào `feature/cine-mode` (agent CLIProxy, mỗi agent một worktree `E:/Projects/tv_wt/*`): CINE_PIPE (engine `three_cine` trong form/runner, catalogue/SKILLS/DIRECTOR cine, series in `<CineActor style="roblox">`, test 485 OK), CINE_CAST (Roblox là mặc định, tóc/đường may/tay/khẩu hình/biểu cảm), CINE_SETS (CineBedroom/Classroom/Kitchen), CINE_FX2 (Rain, Snow, FallingLeaves, Candles, Fire, MagicSwirl, Fireflies, ScreenGlow, CloudShadows, Smoke, WindowRain, CineConfetti), CINE_YARD (CineYard ngoài trời). Hồi quy: webgpu s10 và mẫu toon md5 giống hệt.
- Short thật `nha_tun_dien_anh_thu` (Nhà Tũn tập 7, 40 s, auto): tổng ~63 phút — ý tưởng 1,3 phút, kịch bản 1,3, TTS 0,3, DIRECTOR 8,8, agent cảnh 41,7 (4 agent: 20–42 phút, 46–62 lượt), render thử 2, full 3,4, SOUND 2,6, ghép 0,3, publish 1. mp4 40,1 s.
- Nhận xét: look cine + nhân vật Roblox đúng ý; điểm yếu là BỐ CỤC của agent cảnh (cận quá, nhân vật che nhau/bị vật tiền cảnh che, đầu bị cắt) → việc tiếp: hướng dẫn khung hình + kiểm che khuất/cắt đầu khi render thử, ép dùng `frame()`/helper camera.

## 2026-12-12 — CINE_PIPE: chế độ "three.js Điện ảnh" vào quy trình robo (nhánh `cine/pipe`, chưa commit)
- Form bắt đầu có lựa chọn engine thứ ba `three_cine` ("three.js Điện ảnh (Roblox cine)"); thẻ project có badge "Điện ảnh". `start()` nhận `three_cine` → story.json `engine: "three"`, `renderer: "cine"` (Short và tập dài 16:9). server.py cho phép giá trị mới.
- `projects.renderer()` trả "cine"; `is_gpu()` coi cine là WebGPU. `three_api.catalogue("cine")`: PHẦN 1 = mọi export của lib/cine (kèm chú thích; file mới trong lib/cine tự hiện ở cuối), PHẦN 2 = khối @robo3d cơ bản (shot, kit, motion, actor, props, gpu). webgpu/webgl không liệt kê lib/cine.
- `templates/skills_three_cine.md` → agents/SKILLS.md: không gọi skill three.js, quy tắc ưu tiên (có sẵn → ghép → TSL tự viết + ghi "hiệu ứng mới: …").
- DIRECTOR: `$cine_block` trong director_three.md (cast CineActor style="roblox", set/hiệu ứng/camera, shot 2,5–5 s, mẫu agents/samples/cine_s01.tsx + cine_s02_roblox.tsx); brief_common.md mẫu có mục cine. `series.block(..., renderer="cine")` in `<CineActor style="roblox" …>`.
- Test: `test_pipeline.py` 485 kiểm tra đạt; `node --check app/static/robo.js` ok.
- Còn yếu: cine chưa được chạy với agent thật; catalogue cine ~30k ký tự (gấp đôi webgpu); ở tập dài, giới hạn 2,5–5 s của cine nằm cạnh quy tắc 1,5–3 s / ~3,5 s và chỉ thắng nhờ câu "OVERRIDE"; n_shots chưa tính lại theo shot dài hơn.

## 2026-12-12 — CineActor kiểu "Roblox điện ảnh" (`style="roblox"`)
- Người dùng muốn giữ thiết kế nhân vật Roblox trong look điện ảnh. Agent CINE_ROBLOX (CLIProxy) thêm `lib/cine/character_roblox.tsx`: dáng/khớp đúng RobloxChar, khối bo cạnh, vải có đường may, denim, đế cao su, da nhựa đồ chơi (wrap light), tóc khối có sheen, mặt decal vẽ canvas (chớp mắt, lông mày, khẩu hình theo talk). 21–29k tam giác/nhân vật. `style` mặc định "toon" không đổi (s01 md5 giống hệt).
- Shot mẫu thứ hai: `cine_mau/three/s02.tsx` (Tũn + Mẹ trên sofa, bản sao `robo_runner/templates/three/cine_sample/s02_roblox.tsx`). Render 361 khung (2 shot) = 71 s ≈ 0,2 s/khung.
- Còn yếu: ảnh dàn vai s03 nhân vật nhỏ/nhiều sàn; đường may mờ khi xa; tóc khối đơn giản.

## 2026-12-12 — Mode "three.js Điện ảnh": shot mẫu 6 s (agent qua CLIProxy, mình điều phối)
- Nhánh `feature/cine-mode` (chưa push; push `main` bị bộ phân quyền chặn — người dùng tự push hoặc cho phép). Agent `claude -p` (claude-opus-5.5) qua CLIProxy, script `scratchpad/cine_agent.sh NAME brief [session]`; agent song song chạy trong git worktree riêng `E:/Projects/tv_wt/<tên>` (node_modules là junction) để file viết dở không làm hỏng bundle của agent khác; gộp về bằng merge.
- Agent và kết quả (renderer `"cine"` trong story.json → WebGPU + look cine):
  - CINE_BASE/BASE2: `EngineGPU` nhánh cine (AO, bloom, tone map phim, grade, vignette, grain — `CINE_LOOK`), `lib/cine/{style,materials,shapes,rooms}` (`CineLivingRoom` cửa sổ khoét lỗ, nắng in xuống sàn, hằng `CINE_LIVING`).
  - CINE_ACTOR: `lib/cine/character.tsx` `CineActor` (cùng props/perform() với Actor; ~34–38k tam giác).
  - CINE_FX: `lib/cine/fx.tsx` Curtain, LightShafts (dừng ở bề mặt theo depth), Dust, CineSteam, leafSwayNode, WaterSurface.
  - CINE_CAMERA: `Cam` thêm path/lens1/roll/handheld/follow + `lib/cine/camera.ts` (dollyIn, pushInFace, overShoulder, crane, dollyZoom, frame…).
  - CINE_TOOLING: `robo_render` bắt lỗi WGSL/validation/device lost theo shot (`!!! FAILED` + gợi ý) và cảnh báo `! lệch tông` (độ sáng/bão hoà/cháy).
  - CINE_SHOT/SHOT2: ghép shot mẫu `cine_mau/three/s01.tsx` (bản sao: `robo_runner/templates/three/cine_sample/s01.tsx`).
- Đo: anim 181 khung 720×1280 = 42 s (0,23 s/khung). Look webgpu/WebGL cũ không đổi (s10 md5 giống hệt).
- Lỗi hay gặp: agent dừng giữa chừng ("API Error: 400 orphaned tool_result" qua proxy; hoặc kết thúc lượt sau khi viết kế hoạch) → brief dặn "một tool mỗi lượt, chỉ xem JPG nhỏ, tin nhắn không tool = hết lượt"; tiếp tục bằng `--resume` hoặc agent mới kèm mục "STATE".
- Còn yếu: hơi trà ở khung cuối nằm dưới chân Tũn; Tũn ngồi hơi mép sofa; bóng song cửa mờ; trần/sàn còn nhiều ở khung đầu.

## 2026-12-11 — Render thử three.js: lỗi kèm gợi ý sửa; đo xem có nên giữ trình duyệt sống
- **Đo (1 shot WebGPU, 40%):** tổng 10,2 s = khởi động node ~2 s + mở Chrome 1,1 s + selectComposition 1,1 s + chụp khung 5,4 s; mỗi shot thêm 3–4 s. Giữ Chrome/trang sống giữa các lần (ý "kept-alive session" của vork) chỉ bớt ~4 s/lần ≈ 1 phút cho một agent chạy 19–45 phút (thời gian agent chủ yếu là lượt LLM) → KHÔNG làm daemon.
- `remotion/scripts/robo_render.mjs`: sau chi tiết `!!! FAILED sNN` in thêm dòng `  → Sửa: …` (tối đa 5): tên không có trong "@robo3d" → tên gần nhất (edit distance trên các export của src/three/lib); thiếu import (hook React / export @robo3d); khai báo trùng / trùng với import; prop không tồn tại → xem API3D.md; `>` trong JSX; ENOSPC → "ổ đầy, đừng render lại".
- Thống kê lỗi của agent `nha_tun_webgpu_thu`: Duplicate identifier (5), ENOSPC (5, đúng lỗi ổ C đầy đã sửa), lỗi cú pháp JSX (2). Test 472 OK.

## 2026-12-08 — File tạm của render/agent chuyển sang ổ E, xoá sau mỗi job
- **Nguyên nhân ổ C đầy:** Remotion/puppeteer tạo `puppeteer_dev_chrome_profile-*` (~19 MB/lần) trong `%TEMP%` và KHÔNG xoá kể cả khi render xong bình thường. Lúc đo còn 65 cái (1,2 GB); scratchpad thử nghiệm của phiên Claude có 3,7 GB. Không còn bundle `remotion-webpack-bundle-*` sót.
- `robo_runner/jobs.py`: mọi tiến trình con (Blender, node render, agent claude/agy, ffmpeg, TTS, thumbgen) nhận `TEMP`/`TMP`/`TMPDIR` = `<ROBO_ROOT>/.tmp/<job id>` (đổi gốc bằng `ROBO_TMP`). Thư mục bị xoá khi job kết thúc (kể cả lỗi/hủy, thử lại 3 lần nếu file còn bị giữ). Mỗi lần khởi động job, `sweep_tmp()` dọn thư mục mồ côi (>1 giờ, không thuộc job đang chạy). `.tmp` không khớp `PROJECT_RE` nên không lẫn vào danh sách project.
- `app/remotion_render.py` (`npx remotion render` của topic-video): TEMP riêng `<repo>/.tmp/render-*` (đổi bằng `RENDER_TMP`), xoá trong `finally`.
- Bundle `remotion/.robo_bundle` (đã ở ổ E) VẪN giữ để render thử nhanh; chỉ rút thời gian dọn bản cũ từ 1 ngày xuống 1 giờ (trước có 9 bản, 345 MB).
- Kiểm: render s01 của `nha_tun_webgpu_thu` với TEMP trên E → profile Chrome nằm ở E, số profile ở C không đổi. Test 472 OK. Runner cần restart (khi không có job) để áp dụng.

## 2026-12-08 — @robo3d: cảnh trong nhà tả thực hơn trên WebGPU (WebGL giữ nguyên)
- `lib/kit.tsx`: `GpuContext`/`useGpu()` (EngineGPU bọc cảnh trong Provider) và `surface(kind, color, rough)` — vật liệu có `userData.surface` ("plaster", "ceiling", "wood", "tile", "fabric", "rug", "woodgrain", "metal"); trên WebGL trông như `plastic`.
- `lib/sets.tsx`: tường/trần/sàn của RoomShell/Room/Nha/Truong, sofa, thảm, bàn, ghế, giường, cửa gắn loại bề mặt. Chỉ khi WebGPU:
  - `DayLights`: ánh sáng trời hắt còn 35%, đèn chính 4,2 chiếu ngang từ phía +X (cửa sổ) → bóng dài, nhân vật có mặt sáng/tối (trước: rọi chéo từ phía camera, phẳng). Agent truyền `key1` thì vẫn theo agent.
  - `WindowPane`: spotLight đặt ngoài tường chiếu xuyên cửa sổ thành vệt nắng (đêm: trăng) có bóng.
- `EngineGPU`: node thủ tục dùng chung theo loại bề mặt (vân sàn/đồ gỗ theo thớ, vữa tường, sợi vải/thảm, độ nhám đổi theo vùng); đánh dấu vật liệu đã sửa bằng WeakSet (userData dùng chung). Kênh `untoned` lấy alpha của điểm ảnh.
- Đã thử rồi bỏ: DOF (`DepthOfFieldNode`) ra cả khung một màu; SSR cần lịch sử khung (không hợp render từng khung độc lập).
- Kiểm: 6 shot của `nha_tun_webgpu_thu` + lớp học + ngoài trời (bản sao trong scratchpad); WebGL s10 lệch trung bình 0,2/255. Ô nền sau `PopText` có cả trên WebGL (không phải lỗi WebGPU). Test 467 OK.

## 2026-12-08 — Render thử nhanh hơn (bundle dựng sẵn + esbuild) và giới hạn 4 lần render thử mỗi shot
- **Đo một lần render thử WebGPU cũ (1 shot, 3 khung, GPU rảnh) = 26 s:** tsc 4,7 s, bundle webpack 10,7 s, mở trang 2 s, chụp 8 s. Khi 6 agent chạy cùng lúc: 30–40 s.
- **`remotion/scripts/robo_render.mjs` viết lại:**
  - bundle `src/three/host.tsx` (engine WebGL + WebGPU + `@robo3d`) build MỘT lần, cache `remotion/.robo_bundle/<hash mã src/three + package.json>` (gitignore; tự build lại khi mã engine/lib đổi);
  - shot dịch bằng esbuild (import chỉ được "@robo3d", "react", "three", "three/tsl", "three/webgpu", "./cast"), mã gửi qua inputProps, host chạy bằng `new Function` với `window.__roboMods`;
  - tsc chạy song song, lỗi type vẫn báo `!!! FAILED sNN`.
  - Kết quả: render thử 1 shot WebGPU ~10 s (WebGL ~7 s); render full Short #5 bản sao 145 s, khung giống hệt cách cũ.
- **Giới hạn:** khi `--out` là `agents/out_<NAME>`, mỗi shot tối đa `ROBO_TEST_LIMIT` (4) lần render thử, đếm trong `.test_counts.json`; in "còn N lần" / "lần CUỐI"; quá thì chỉ typecheck, in `LIMIT sNN`. `agents.start_agent` xoá bộ đếm khi giao việc mới (các lần resume trong run_agent.sh vẫn chung). Brief three: đoạn "Budget" (lên kế hoạch trước khi render, test mọi shot một lệnh, sửa một lượt), DIRECTOR chép nguyên.
- **Short thử WebGPU đầu tiên (`nha_tun_webgpu_thu`, tập 6 Nhà Tũn, 18 shot, 6 agent):** chạy tự động tới video 40 s. Agent cảnh 19–45 phút, 99–219 lượt, 8–37 lần render (trước khi có giới hạn); mỗi agent gọi Skill 1–4 lần (camera-direction, lighting-and-gi); DIRECTOR không gọi skill.

## 2026-12-08 — Engine three.js WebGPU vào pipeline; agent cảnh dùng skill three.js
- **Renderer theo project:** `story.json "renderer": "webgpu"` (runner tự ghi cho mọi project three.js mới tạo); project three cũ không có trường này vẫn render WebGL như trước. `projects.renderer(d)`.
- **`remotion/src/three/EngineGPU.tsx`:** dùng chung `Scene` (camera, error boundary, Checker) với `Engine.tsx`; `ThreeWebGPUCanvas` + `RenderPipeline`: MSAA 4×, GTAO, bloom (ngưỡng 1.4), Neutral tone mapping exposure 1.1, env RoomEnvironment 0.3, vi nhám cho nhựa (MỘT node dùng chung — node riêng mỗi vật liệu = mỗi vật liệu một shader, render full chậm hẳn).
  - Vật `toneMapped=false` (chữ, bảng, màn hình) + màu nền: ghi 1 vào kênh MRT `untoned`, bước cuối trộn màu gốc vào → không cần bản vá nghịch đảo ACES của WebGL.
  - **Không** nâng MeshStandard → MeshPhysical (clearcoat): `library.addMaterial` với kiểu đã có chỉ cảnh báo rồi bỏ qua (bản thử hôm qua thật ra chưa có clearcoat); ép bằng `materialNodes.set` thì uniform đọc `sheenColor`… từ vật liệu gốc → render full lỗi `reading 'r'`.
- **`lib/gpu.tsx`** (chỉ WebGPU, API3D.md ghi rõ): `SkyDome` (SkyMesh, mây đứng yên), `SunLight` (nắng + trời + viền, cùng elev/az với SkyDome), `Grass` (cỏ instanced có gió theo t, vùng `clear`, không tính vào Checker), `LeafyTree` (mergeVertices trước khi làm méo tán — không thì tán lởm chởm).
- **`scripts/robo_render.mjs`:** renderer webgpu → EngineGPU + Chrome cài trên máy (`ROBO_CHROME`, mặc định `C:/Program Files/Google/Chrome/Application/chrome.exe`, `chromeMode: chrome-for-testing`).
- **Đo trên bản sao Short #5 (20 shot, 1234 khung, 720×1280):** full WebGPU 149 s (WebGL ~75 s); test 4 ảnh ~27 s kể cả bundle. Cảnh trong nhà + ngoài trời thử đều ổn; so sánh `scratchpad/compare_webgl_webgpu.mp4` (s20 bản sao thay bằng shot thử ngoài trời). Ghi chú chỉnh tiếp: bản WebGPU ấm/sáng hơn, có quầng bloom nhẹ sau đầu nhân vật cạnh tường sáng.
- **Skill cho agent:**
  - Cài bộ scottstts (28 skill `threejs-*`, chỉ file .md, không script) vào `~/.claude/skills` và `~/.agents/skills`; chép thêm bộ CloudAI-X vào `~/.agents/skills` cho agy. Không đưa vào repo (GPL).
  - `run_agent.sh` (mark `AGENT_SKILLS`, hash bản `AGY_CMD_ALL` vào `OLD_RUNNERS`): `--allowedTools` thêm `Skill`; nếu có `agents/SKILLS.md` thì đưa vào `--append-system-prompt` (claude) và vào đầu prompt (agy); agy được `read_file(~/.agents/skills)`.
  - DIRECTOR step chép `templates/skills_three_{webgpu|webgl}.md` → `agents/SKILLS.md`: skill phải mở (camera-direction, lighting-and-gi + một skill theo nhu cầu shot), tối đa 3; luật project thắng skill (engine giữ renderer/tone mapping/hậu kỳ; chuyển động chỉ theo t; Actor từ cast).
  - Thử thật: claude qua CLIProxy gọi Skill `threejs-camera-direction` (3 lượt) và agy đọc SKILL.md trong `~/.agents/skills` (1 lượt) đều được.
- UI: nhãn "three.js WebGPU (nhanh, thử nghiệm)". Test 467 OK, tsc OK. Chưa chạy một Short mới từ đầu bằng WebGPU.

## 2026-12-07 — Bản thử "Roblox trau chuốt kiểu AAA" bằng WebGPU (spike, chưa vào pipeline)
- **WebGPU trong Remotion:** Chrome rút gọn (headless shell) của Remotion thấy RTX 3080 nhưng `requestDevice` lỗi do thiếu `dxil.dll`. Trỏ `browserExecutable` sang Chrome đã cài (`C:/Program Files/Google/Chrome/Application/chrome.exe`) + `chromeMode: "chrome-for-testing"` + `gl: "angle"` thì chạy được (adapter nvidia/ampere). `gl: "vulkan"` không có adapter. Remotion có sẵn `ThreeWebGPUCanvas` (`@remotion/three/webgpu`). Kiểm bằng `remotion/scripts/spike/webgpu_probe.mjs`.
- **Cảnh thử** `remotion/src/three/spike/Backyard.tsx` (+ `entry.tsx`, `scripts/spike/render_spike.mjs`): sân sau, Bố + Tũn diễn bằng `Actor`/`act` như cũ, hai bản:
  - Before: `Engine` hiện tại (WebGL).
  - After (WebGPU): `SkyMesh` (mây đứng yên — SkyMesh dùng đồng hồ thật cho mây), một mặt trời trùng hướng với trời, trời fill thấp, đèn viền sau lưng; 60k lá cỏ instanced có gió TSL theo `t` (thuộc tính `ipos` cho vị trí gốc); đất có nhiễu màu; cây thủ tục (thân, cành, 26 cụm tán); vật liệu nhựa → `MeshPhysicalNodeMaterial` clearcoat 0.18 + vi nhám; hậu kỳ `RenderPipeline`: MSAA 4×, GTAO, bloom chỉ phần rất sáng, Neutral tone mapping (AgX làm nhạt màu Roblox).
- **Thời gian (720×1280, 120 khung):** Before 6,3 s, After 22,0 s (~3,5×). Ước tính Short 40 s: ~1 phút → ~4 phút. Ảnh tĩnh: 1,9 s → 6,5 s.
- **Còn thiếu để vào pipeline:** Quality cũ (shader patch inverse-ACES cho Label/nền) chỉ chạy WebGL; Checker; cỏ/cây/trời thành component `@robo3d`; renderer phải dùng Chrome đã cài; vải tối vẫn hơi xám do fill trời. Ý tưởng theo skill pack scottstts, code tự viết (repo có phần GPL-3.0).
- Kết quả: `remotion/out/spike/` (không commit).

## 2026-12-07 — Brief three.js thêm mục "Camera, light and props" (từ skill pack scottstts)
- Hỏi lại thì skill đã cài hôm trước là **CloudAI-X/threejs-skills** (13 skill trong `~/.claude/skills`), không phải repo `scottstts/Threejs-Awesome-Graphics-Agent-Skills` người dùng muốn. Và agent cảnh chưa từng gọi skill nào (0 lần trong transcript video #5); agy cũng không đọc `~/.claude/skills`.
- Đã tải repo scottstts (tarball 180 MB, chỉ giải nén file .md vào scratchpad, không chạy script nào, không cài vào `~/.claude/skills`). Repo thiên về đồ hoạ tả thực WebGPU/TSL (đại dương FFT, mây thể tích, vật liệu thủ tục…), phần lớn không hợp phong cách khối của mình.
- Chắt các quy tắc dùng được (camera-direction, lighting-and-gi/subject lighting, procedural-animation, procedural-geometry, visual-validation) thành mục **"Camera, light and props"** trong `templates/three/brief_common.md`: tiêu cự 35–50/70–85/24–28 mm, giữ một lens mỗi shot, chiều cao camera, một chuyển động camera; một đèn key của set, không tăng ambient hay emissive để chữa mặt tối, không chiếu từ dưới; đèn/màn hình trong khung có pointLight nhỏ không đổ bóng; tách nhân vật khỏi nền; không thêm post-processing; đạo cụ tự dựng phải chạm đất, nhấc 0,01 tránh nhấp nháy, không mỏng như giấy; xét cả 3 khung của dải.
- `templates/director_three.md`: DIRECTOR phải chép nguyên mục này vào brief_common của project. Áp dụng từ video three.js tiếp theo; video #5 chưa chạy lại với brief mới.
- Test 463 OK.

## 2026-12-07 — Kiro TOOL_USE_RESULT_MISMATCH do ảnh dải 3 khung; agy được command(*)
- **Nguyên nhân Kiro lỗi (mọi agent cảnh three.js, ~90 s):** dải `test_sNN_strip.png` 864×512 nặng ~340 KB (~450 KB base64). Agent Read song song 2 dải trong một lượt → body ~1,9 MB, vượt ngưỡng ~900 KB của Kiro → Kiro cắt đầu hội thoại → 400 `TOOL_USE_RESULT_MISMATCH`. Bản sửa cũ (`trim_images`, 700 KB) không cứu được vì nó chỉ bỏ ảnh của các tin *trước*, luôn giữ ảnh của tin cuối — mà cả hai ảnh đều nằm ở tin cuối. Đo từ transcript agent G (`~/.claude/projects/E--Projects-robo-videos-video-20261207-1058/3380d170-….jsonl`).
- **Sửa:**
  - `remotion/scripts/robo_render.mjs`: dải ghi thành `test_sNN_strip.jpg` (ffmpeg `-q:v 3`, ~79 KB thay vì 340 KB); brief three (`templates/three/brief_common.md` và bản trong video #5) đổi theo.
  - `modelfwd.trim_images`: hết ảnh cũ mà vẫn vượt ngưỡng thì bỏ các ảnh đầu của tin cuối, luôn giữ ảnh cuối cùng (dòng chữ nhắc Read lại từng ảnh một). Test mới.
- **agy:** người dùng cho phép `command(*)` (agy 1.5 không khớp luật hẹp cho `node <script> …` dưới bất kỳ dạng nào). `run_agent.sh` mark `AGY_CMD_ALL`, quyền file vẫn chỉ trong project, vẫn không dùng `--dangerously-skip-permissions`; hash bản `AGY_PERMISSIONS` vào `OLD_RUNNERS`.
- Test: 463 kiểm tra OK. Runner đã restart; chạy lại agent A–G của video_20261207_1058.
- **Kết quả chạy lại:** cả 7 agent xong trên Kiro ngay lần thử 1 (7–16 phút, 19–85 lượt), không còn lỗi tool_result; 17/20 shot được sửa sau vòng xem dải 3 khung. Full render (preview) 75 s, compose 15 s → `output/robo/video_20261207_1058/preview.mp4`. Chưa ghi vào `frames/` / mp4 chính của project (chưa duyệt hình). Đường agy chưa được dùng thật lần nào sau khi có command(*).

---

## 2026-12-07 — Chạy thử Short three.js #5 với diễn xuất mới; sửa agy 1.5 và renderer

- **Video `video_20261207_1058`** (Bá Thước #5, 40 s, auto):
  - ideas → DIRECTOR mất 11 phút; DIRECTOR đã đưa `name` vào cast, act vào shotlist.
  - **Agent cảnh:** cả 7 agent viết đủ 20 shot có `t={t}`/`act`, render thử dải 3 khung một lần. Sau 1,5–3 phút, Kiro báo `API Error 400 … tool_result không khớp`.
  - Model dự phòng qua agy chết ngay khi khởi động: `--settings: unknown setting "permission"`. agy tự cập nhật lên 1.5.25 (06/12 20:39) và đổi khoá thành `permissions`.
  - Sau khi sửa và bấm Chạy lại: runner thấy đủ file shot nên đi thẳng sang test (20 s), full (80 s), sound, audio, publish. Xong lúc 12:30.
  - Trong mp4: nhân vật cử động và có cử chỉ. Một số shot camera đặt sát người hoặc tối (s13 cận gót chân trong cảnh đêm), vì agent chưa kịp xem lại dải 3 khung.
- **Sửa:**
  - `templates/run_agent.sh`: dùng khoá `{"permissions":{"allow":…}}`, kèm `RUNNER_MARK = "AGY_PERMISSIONS"`; hash bản NODE_ALLOW được thêm vào `OLD_RUNNERS`, để project cũ tự nâng cấp khi chạy lại agent. Đã gọi thử agy với khoá mới: trả lời bình thường.
  - `robo_render.mjs`: `process.chdir(remotion/)`. Trước đây Remotion tải `chrome-headless-shell` (khoảng 270 MB) vào `<project>/.remotion` và `<project>/three/.remotion`; còn 6 thư mục như vậy trong `robo-videos`, chưa xoá.
  - `Engine` Checker: thêm kiểm "khung bị che". Bắn lưới 7×7 tia; tính vật cỡ người hoặc đồ đạc (bán kính bao ≤ 2.5) nằm trong 1.6 trước camera; báo khi ≥ 30% số tia trúng. Không tính tường, sàn, bảng lớn, vì bản đầu báo nhầm 6 shot do tia trúng các thứ đó.
  - `pipeline._run_full`: thông báo "render full (three.js/Blender)" theo engine.
- **Kiểm:** `test_pipeline.py` OK 462 (một lần có `ConnectionAbortedError` ngẫu nhiên, chạy lại thì đạt); `tsc` sạch.
- **Chưa làm:** chưa có lần chạy nào mà agent đi hết vòng sửa theo dải 3 khung. Kiro hay ngắt giữa chừng; giờ lúc đó sẽ chuyển sang Gemini qua agy.

---

## 2026-12-07 — three.js: diễn xuất, kiểm chồng hình, ánh sáng (nhánh `feature/threejs-poc`)

- **Lý do:** người dùng thấy bản three.js thô cứng, hay bị vật thể chồng lên nhau, animation đơ. Nguyên nhân:
  - `@robo3d` không có động tác dựng sẵn như `anim_idle`/`anim_run` của `lib.py`; tư thế là hằng số. Short #3 có 6/18 shot không có chút dao động nào.
  - Agent chỉ xem một khung ở giữa shot.
  - Ánh sáng chỉ có bóng PCF cứng, vì three 0.187 đã bỏ PCFSoft; không có AO hay ánh sáng môi trường.
- **Diễn xuất** (`lib/motion.tsx` mới):
  - `keys`/`keysV`: keyframe có ease kiểu Blender (inOut, outBack, outElastic, outBounce…), cùng `spring`, `wobble`, `fade`.
  - `POSES` đặt tên sẵn; `mixPose`/`addPose`/`mirrorPose`/`poseKeys`.
  - `Actor` nhận thêm `t`, `act`, `idle`, `seed`, `name`. Có `t` thì nhân vật tự thở, đung đưa và chớp mắt.
  - `act`:
    - di chuyển: walk/run/tiptoe theo path (chân không trượt, tự quay theo hướng đi), turn, jump (nhún, co giãn);
    - talk: miệng mở/đóng, đầu và tay vung nhẹ;
    - khoảng 20 cử chỉ (wave, cheer, point, shrug, facepalm, think, clap, nod, headShake, laugh, jolt, cry, dance…), mỗi cử chỉ trộn vào/ra mượt.
  - `Roblox.tsx`: thêm mặt chớp mắt, miệng nói 3 mức, `lift`/`squash`.
- **Kiểm chồng hình:**
  - `Engine` thêm `Checker`, chỉ chạy khi `inputProps.check`. Nó kiểm người–người (trụ), người–đồ vật (từng khối của vật có `userData.robo.kind="solid"`; Table/Stool/Chair/Sofa/Bed/Tree/StreetLamp đã được gắn, đồ tự dựng thì bọc `<Solid name>`), và camera nằm trong người/vật.
  - Renderer in `  ! chồng hình sNN t=… …` sau `rendered sNN`.
  - `--frames 3`: render đầu/giữa/cuối shot rồi ghép `test_sNN_strip.png` bằng ffmpeg. `test_sNN.png` vẫn là khung giữa.
- **Ánh sáng** (`Engine` `Quality`):
  - RoomEnvironment (PMREM, cường độ 0.32), bóng PCF radius 5, EffectComposer với GTAO + OutputPass, MSAA 4 mẫu.
  - Vật `toneMapped=false` và màu nền được bù nghịch đảo ACES trong shader, để chữ và biển không bị nhạt khi đi qua OutputPass.
  - `ROBO_LOOK=flat` tắt hết để so sánh.
  - Render full Short #3: 75 s (trước 84 s), không chậm đi.
- **Brief và mẫu:**
  - `templates/three/brief_common.md`: thêm mục Acting và Space; lệnh test có `--frames 3`; phải sửa mọi dòng chồng hình.
  - `director_three.md`: shotlist ghi ai nói lúc nào và mỗi vai làm act gì; cast có `name`.
  - Mẫu `s01`–`s03`, `cast.tsx`, `shotlist.md` dùng `t`/`act`.
  - `three_api.py` đưa motion.tsx vào thứ tự.
- **Kiểm:**
  - `tsc` sạch; mẫu render đủ cả ba shot.
  - Demo `output/three_long/demo_dien_xuat.mp4` (9 s).
  - Bước kiểm bắt đúng các lỗi chồng hình được cài sẵn.
  - `test_pipeline.py`: OK 462. Có một lần trượt ở bước "ideas -> pick waiting", chạy lại thì đạt.
- **Chưa làm:**
  - Chưa chạy thật một video mới với brief mới; project cũ không đổi brief.
  - Vẫn còn 251 thư mục `%TEMP%\remotion-webpack-bundle-*` cũ (khoảng 8 GB), chưa xoá vì người dùng chưa đồng ý.

---

## 2026-12-07 — Render thử three.js: bỏ tranh chấp giữa các agent

- **Vấn đề:** bước dựng cảnh three.js chậm (Short #3 mất 22 phút cho 6 agent; mỗi agent 12–22 phút).
  - Log agent cho thấy 40–60% thời gian là chờ `robo_render.mjs test`: trung bình 25–65 s mỗi lần, lâu nhất 4 phút 38 s; khi máy rảnh chỉ 10–16 s.
  - Nguyên nhân là mọi agent của một video dùng chung workspace `remotion/src/three/robo/<project>/`, và mỗi lần chạy lại `rmSync` thư mục đó. Agent này xoá bản build của agent kia đang dùng, gây lỗi bundle hoặc EPERM: tập dài #4 có 46/195 lần render thử bị lỗi. Agent phải tự viết vòng lặp thử lại kèm `sleep`, có lúc ảnh không đổi dù đã sửa code.
  - Ngoài ra, mỗi lần render thử đều typecheck và bundle **tất cả** shot.
- **Sửa** (`remotion/scripts/robo_render.mjs`):
  - Mỗi lần chạy dùng một workspace riêng `robo/<project>__<pid>_<t>`; khi thoát thì xoá cả workspace lẫn thư mục bundle tạm của Remotion. Trước đây thư mục bundle bị bỏ lại trong `%TEMP%\remotion-webpack-bundle-*`, khoảng 33 MB mỗi lần, hiện còn 251 thư mục cũ chưa xoá. Workspace bỏ lại quá 3 giờ sẽ được tự dọn.
  - Chế độ `test` với danh sách shot: chỉ typecheck và bundle `cast.tsx` cùng các shot được hỏi.
  - Tắt cache webpack (mỗi lần một entry nên cache không trúng, lại bị nhiều tiến trình ghi cùng lúc). Đo thử: bật hay tắt đều khoảng 15 s. Muốn bật lại thì đặt `ROBO_THREE_WEBPACK_CACHE=1`.
  - Brief (`director_three.md` và `three/brief_common.md`): lệnh test an toàn khi chạy song song, không cần lặp hay `sleep`.
- **Kiểm:**
  - 1 lần render thử: 15 s;
  - **6 lần song song (18 shot): 41 s, tất cả đều `rendered`**, không còn thư mục rác;
  - shot lỗi type và shot không tồn tại vẫn báo `!!! FAILED`;
  - anim 20% ra đủ 1186 khung;
  - `test_pipeline.py`: OK 462.
- Hiệu quả trên một video thật chưa đo; sẽ thấy ở lần chạy three.js tiếp theo.

---

## 2026-12-07 — three.js thành engine thứ hai của pipeline robo (nhánh `feature/threejs-poc`)

- **Commit:**
  - 3bb0325: lib `@robo3d`, Engine, renderer;
  - 24f8da8: runner;
  - 89eeca1: UI.
- **Chọn engine:** form "Video mới" có thêm "Engine: Blender / three.js". Giá trị lưu ở `story.json` (`"engine": "three"`) và `pipeline.input.engine`; API `/pipeline/start` nhận `engine`. Dùng được cho cả Shorts lẫn tập dài 16:9.
- **Thư viện `remotion/src/three/lib` (import qua `@robo3d`):**
  - `kit`, `Roblox`;
  - `actor`: `<Actor look at rotz sit pose face acc>` kèm phụ kiện cape, longHair, bow, braid, skirt, ruler, kính, mũ…;
  - `props`, `sets`: Room, Table, Stool, Chair, Sofa, Bed, Door, Tree, StreetLamp, Sky, Ground, đèn ngày/đêm;
  - `shot`: kiểu Shot/Cam.
- **`Engine.tsx`:** một canvas cho cả video. FOV khớp Blender cho mọi khung: 2·atan(18·H/W/lens). Shot lỗi chỉ hiện nền đỏ và log `!!! FAILED sNN`, không làm hỏng các shot khác.
- **`remotion/scripts/robo_render.mjs <project> test|anim <res> [shots] --out <dir>`:**
  - chép `three/*.tsx` (gồm `cast.tsx`) vào `src/three/robo/<project>/` (gitignore);
  - typecheck từng shot;
  - bundle một lần rồi `renderStill` / `renderFrames` bằng GPU (angle);
  - ghi `frames/0001.png…` đúng quy ước Blender; dòng log giống Blender nên `jobs.py` đọc tiến độ như cũ.
- **Runner:**
  - `projects.engine` / `shot_file` / `shots`;
  - `jobs` gọi node khi engine là three;
  - `direction_problems` đòi `three/cast.tsx` và tiêu đề brief `three/sNN.tsx`;
  - DIRECTOR dùng `templates/director_three.md`, mẫu trong `templates/three/`, catalogue `agents/API3D.md` sinh bằng `three_api.py`;
  - `make_wide` của three chỉ sửa `make_captions.py`.
- **Agent:** `run_agent.sh` cho phép `node` (mark `NODE_ALLOW`; bản `AGY_FALLBACK` cũ được tự nâng cấp).
- **Bible:** `nha_tun.json` có thêm trường `three` cho 6 vai; bản sao lưu là `nha_tun.json.bak_20261207`.
- **Test:** 462 kiểm tra đạt. Đã restart runner (lúc đó không có job nào).
- **Chạy thật Short `video_20261207_0113`** (Bá Thước #3, "lời hứa hoá bóng bay", 39,5 s, auto) mất khoảng 50 phút tổng:
  - DIRECTOR 18 phút;
  - **agent cảnh 22 phút** (Blender tập #1: 1 giờ 26 phút);
  - test 18/18 đạt trong 42 s;
  - **render full 84 s**;
  - publish xong (không upload YouTube).
- **Skill:** đã cài 13 skill three.js (cloudai-x/threejs-skills, MIT) vào `~/.claude/skills`. Đã rà trước: chỉ là tài liệu. Agent `claude -p` dùng được.
- **Tập dài 16:9 three.js** `video_20261207_0203` (Bá Thước #4, 178,5 s, 1280×720, auto) chạy xong trong khoảng 72 phút:
  - DIRECTOR 23 phút, 51 shot;
  - agent cảnh 37 phút (18 brief, hàng đợi 6 agent);
  - test 51/51 đạt trong 47 s;
  - **render full 5356 khung trong 156 s** (Blender ước khoảng 2,5 giờ);
  - ghép 45 s; phụ đề ngang đúng vị trí;
  - publish xong (không upload YouTube).
- Câu dặn tập dài cho DIRECTOR không còn nhắc lib.py của Blender (0c11677). Câu mới có hiệu lực từ lần restart runner sau.

## 2026-12-07 — Short đầy đủ bằng three.js: dựng lại "Chuyện nhà Bá Thước #1" (nhánh `feature/threejs-poc`)

- **Nguồn:** `robo-videos/video_20261129_1121` (48,9 s, 23 shot), chỉ đọc. Giữ nguyên kịch bản, âm thanh `audio/mix.m4a` (VieNeu + nhạc + sfx) và phụ đề `captions.ass`; dựng lại toàn bộ hình theo `shotlist.md`.
- **Code:** `remotion/src/three/short/`. Composition `ThreeShort` (1467 khung) đăng ký trong entry riêng `src/three/index.ts`.
  - `cast.tsx`: Bố (tóc bạc dài, áo choàng sao), Mẹ (nơ, bím, váy), Bá Thước (thước sau lưng), cô giáo (quầng thâm), Bi, ông Bảy, học sinh phụ. Hệ số chiều cao 0.92 để khớp R6 của Blender.
  - `sets.tsx`: 4 bối cảnh nhà / bếp / lớp / ngõ, mỗi bối cảnh có đèn ngày và đêm riêng.
  - `props.tsx`: bút chì khổng lồ, tờ đề, sơ đồ cột, chữ bật, lấp lánh, zzz, mưa, sao, vụn tẩy.
  - `shots.tsx`: 23 shot. Toạ độ và camera chép thẳng từ shotlist (Blender), đổi trục bằng `B()`.
  - `Short.tsx`: một ThreeCanvas cho cả video, đổi cảnh theo khung. Phụ đề HTML có font, cỡ chữ, viền, vị trí và màu đỏ giống ASS.
- **FOV:** với khung dọc 720×1280, Blender (sensor 36 mm, fit AUTO) khớp với cảm biến đặt theo chiều ngang. Công thức: fov dọc = 2·atan(18·1280/720 / lens). Tính theo cạnh dọc thì hình bị zoom gấp 1,78 lần.
- **Dữ liệu chạy:** nằm ở `output/three_short/public/` (gitignore).
  - `mix.m4a` chép từ project.
  - `caps.json` tạo từ captions.ass bằng một script Python nhỏ (đọc dòng Dialogue, tách màu `\c&H..&`).
  - Lệnh render: `npx remotion render src/three/index.ts ThreeShort ../output/three_short/three_short.mp4 --gl=angle --public-dir=../output/three_short/public`.
- **Kết quả:**
  - `output/three_short/three_short.mp4` (720×1280, 48,9 s, 21,6 MB);
  - `so_sanh_blender_vs_three.mp4`: Blender bên trái, three.js bên phải.
- **Thời gian render (RTX 3080, angle):**
  - full **89 s**;
  - nháp nửa độ phân giải 75 s;
  - Blender full của tập này khoảng 24 phút trở lên. Riêng bước scenes do agent làm đã mất 1 giờ 26 phút.
- **Hạn chế:**
  - chuyển động đơn giản hơn bản Blender: ít diễn xuất tay, chưa có DOF, chưa có hậu kỳ hay AO;
  - một số shot cận bị nhân vật che (s13, s17);
  - ánh sáng phẳng hơn Cycles.
- **Chưa làm:**
  - brief cho agent viết shot three.js;
  - nối vào robo_runner (form chọn engine, bước render và compose);
  - thư viện nhân vật dùng chung với bible.

## 2026-12-06 — Bài thử dựng cảnh bằng three.js thay Blender (nhánh `feature/threejs-poc`)

- Trước khi tạo nhánh đã kiểm tra: main sạch, mọi nhánh feature đều đã merge vào main.
- Cài vào `remotion/`, ghim đúng phiên bản: `@remotion/three@4.0.529`, `three@0.187.0`, `@react-three/fiber@9.8.2`, `@types/three@0.187.0` (dev).
  - Container app dùng volume node_modules riêng; khi nào dùng trong container thì cần `npm install` lại.
- Code nằm trong `remotion/src/three/`, có entry riêng (`src/three/index.ts`), không đăng ký vào Root chính nên các style hiện có không bị ảnh hưởng:
  - `kit.tsx`: hộp bo cạnh (RoundedBoxGeometry), vật liệu dùng chung, texture vẽ bằng canvas, PRNG có seed;
  - `Roblox.tsx`: nhân vật R6. Khớp là group, mặt là decal canvas (happy/laugh/surprised), tóc spiky (Bá Thước) hoặc bob (Mẹ);
  - `Room.tsx`: phòng khách gồm sàn gỗ procedural, cửa sổ, lịch "12", sofa, bàn, cây, thảm, vợt;
  - `ThreePoc.tsx`: shot 5 s, 720×1280. Bá Thước nhảy 120 BPM, Mẹ giật mình, camera đẩy vào rồi lượn vòng. Mọi chuyển động tính từ `useCurrentFrame()`.
- Render 150 khung bằng `npx remotion render src/three/index.ts ThreePoc <out> --gl=angle`:
  - **GPU (angle, RTX 3080) mất 25 s**;
  - **CPU (swangle) mất 57 s**.
  - Blender full mất khoảng 24 phút cho Short 40 s (khoảng 3 phút cho 5 s).
- Kết quả ở `output/three_poc/`: hai file mp4, các ảnh still và `strip.png`. Thư mục này bị gitignore.
- Hạn chế đã thấy:
  - sofa còn hơi sọc bóng (shadow acne);
  - chưa có AO hay hậu kỳ;
  - chất lượng ánh sáng kém Cycles nhưng ổn cho phong cách Roblox.
- Chưa làm:
  - port đủ `char()` của bible;
  - phụ đề và giọng;
  - brief cho agent;
  - lựa chọn "three.js" trong form.

## 2026-12-06 — Dọn cache Hugging Face trùng ở D:\hf-cache

- `HF_HOME=D:\hf-cache` là biến môi trường hệ thống, không có trong `.env`.
- Cache đang dùng:
  - `music_engine/hf-cache` (stable-audio-open-1.0, khoảng 9,5 GB) cho container `topic-video-music`;
  - model VieNeu nằm trong docker volume `yt-translate_vieneu-models`.
- Theo yêu cầu người dùng, đã xoá 3 model VieNeu trùng trong `D:\hf-cache\hub`: VieNeu-TTS, neucodec, w2v-bert-2.0 (khoảng 4,3 GB). Cả 3 tải lại được.
- Còn lại khoảng 4,3 GB, chưa tìm thấy code nào dùng:
  - faster-whisper-large-v3 / small (bản small tải ngày 24/11, chưa rõ do đâu);
  - `blobs` lẻ;
  - thư mục rỗng của stable-audio và clip-vit.
- Sau khi xoá, container `yt-translate-vieneu` vẫn healthy.

## 2026-12-03 — Model dự phòng của agent chạy bằng agy thay vì CLIProxy
- `robo_runner/templates/run_agent.sh` có mark mới `AGY_FALLBACK`. Khi Kiro lỗi, hoặc khi start với `AGENT_START_FALLBACK=1`, các lần thử còn lại gọi Antigravity CLI. Dự phòng không còn đi qua CLIProxy và forwarder `/m/<model>`. Lệnh gọi:
  ```
  agy -p "<hướng dẫn + prompt>" --model $AGENT_FALLBACK_MODEL --mode accept-edits --add-dir <project> --settings '{"permission":{"allow":[...]}}' --output-format json --print-timeout ${AGENT_AGY_TIMEOUT:-2h}
  ```
  - Model mặc định vẫn là `gemini-4-neon-xhigh`.
  - Không dùng cờ bỏ qua kiểm tra quyền. Danh sách allow chỉ gồm Blender 5.1 (đường dẫn đầy đủ và tên), `python`, và `read_file`/`write_file` trên thư mục project. Thêm quyền qua `AGENT_AGY_ALLOW`, tìm agy qua `AGY_BIN` hoặc `~/.gemini/bin/agy.exe`. Không có agy thì không chạy dự phòng.
- **Kết quả:**
  - JSON của agy được đổi về dạng của `claude -p` (`result`, `is_error`, `num_turns`, `via: "agy"`) và ghi vào `agents/<X>.json`, nên `_result` và UI đọc như cũ.
  - Bản gốc nằm ở `<X>_tryN.agy.json`, stderr ghi thêm vào `<X>.err`.
  - Nếu agy trả `retryable:false` (ví dụ 403 ToS) thì dừng ngay với `try N: fatal`.
- `agents.py`:
  - `RUNNER_MARK` đổi sang `AGY_FALLBACK`.
  - Hash của bản KIRO_WATCH được thêm vào `OLD_RUNNERS`, nên các project đang dùng bản cũ được vá khi chạy agent kế tiếp; bản cũ lưu ở `.bak`.
  - Runner cần restart để nhận thay đổi. Lúc commit đang có job test của video_20261202_2131 chạy nên chưa restart.
- **Test:** chạy `run_agent.sh` thật bằng Git Bash, dùng `claude` và `agy` giả. Kiểm tra: chuyển sang agy sau API Error, tham số và quyền, map kết quả, dừng khi gặp fatal, khởi động thẳng bằng dự phòng. Tổng 437 kiểm tra OK.
- **Chưa kiểm chứng với agy thật:** tài khoản Antigravity đang bị khoá (403 ToS), còn `--mode auto` không có với tài khoản này. Còn hai điểm chưa rõ:
  - cú pháp khớp của `command(...)`: dùng đường dẫn đầy đủ hay tên;
  - ở chế độ accept-edits, agy có tự từ chối lệnh shell ngoài danh sách không.
  - Khi tài khoản mở lại, cần thử một agent cảnh với `AGENT_START_FALLBACK=1`.

## 2026-12-03 — Nút "Chạy lại bước này" (và Hủy/Tiếp tục/Bỏ qua) không làm gì
- Nguyên nhân: `flowAction(action, ask)` trong `app/static/robo.js` đặt tên tham số là `ask`, che mất hàm `ask()` (hộp xác nhận trong trang, có từ 8a49844). `ask(ask)` ném TypeError ngoài try nên bấm không có phản hồi. Đã đổi tên tham số thành `question`; cần tải lại trang để nhận JS mới.
- Video "Vì sao đọc sách trên xe bị say" (video_20261202_2131): bước Cảnh lỗi do agent U chuyển sang model dự phòng Gemini và bị 403, vì tài khoản Google bị khoá. Lần thử 1 trên Kiro đã ghi đủ s66–s69, nên lúc chạy lại (gọi API) bước Cảnh được coi là xong và pipeline đi tiếp sang bước test. Lưu ý: khi Kiro lỗi, model dự phòng `gemini-4-neon-xhigh` vẫn đi qua tài khoản Google đang bị khoá.

## 2026-12-03 — Thử thumbgen bằng Codex CLI rồi bỏ
- Đã thử đổi thumbgen sang `codex exec`, đưa thẳng ảnh ref và prompt tab Đăng. Chạy tay mất 52 s, nhưng trong job runner thì treo hơn 10 phút sau khi nạp MCP server. Theo yêu cầu người dùng đã revert, không commit; thumbgen vẫn dùng agy (e4d2c26). Đừng dùng codex cho thumbnail.
- Lưu ý: tài khoản Antigravity vẫn đang bị khoá (403 ToS) lúc ghi mục này.

## 2026-12-03 — Thumbnail báo "agy trả ERROR": tài khoản Antigravity bị khoá
- Video `video_20261202_2203` (Thị trấn hò hét lệch nhịp) gen thumbnail lỗi "agy trả ERROR:" (rỗng).
- Gọi agy tối giản: `PERMISSION_DENIED (403)` "This service has been disabled in this account for violation of Terms of Service", `retryable:false`. Lúc 00:22 agy vẫn vẽ được, đến 00:47 thì bị khoá. Đây không phải lỗi code; người dùng cần gửi kháng nghị với Google, hoặc chuyển thumbgen sang backend khác (bản CLIProxy cũ nằm trước commit 98de362).
- `thumbgen.py`: thông báo lỗi giờ lấy trường `error` của agy. Nếu stderr báo `retryable:false` thì dừng luôn, không thử lại sau 15 s.

## 2026-12-03 — Bước agent tự chờ khi đã đủ 6 agent
- **Lỗi:** video "Thị trấn hò hét lệch nhịp" (`video_20261202_2203`) hỏng ở bước SOUND với lỗi "Đã có 6 agent đang chạy (tối đa 6)", vì agent cảnh của `video_20261202_2131` chiếm hết chỗ. Bấm Chạy lại lúc đó cũng hỏng theo lý do này.
- Đã bấm retry hộ khi còn 4 agent, SOUND đã chạy.
- **Sửa:**
  - `agents.start_agent` ném `jobs.Full` (lớp con của `Busy`) khi hết chỗ.
  - `pipeline._launch` bắt `Full`:
    - để bước ở `running` với `steps[step].wait` cùng message "đang chờ chỗ trống agent";
    - hẹn `_tick` (WAIT_RETRY 30 s), lượt đó gọi lại `_launch`.
  - `_reconcile` hẹn lại timer sau khi runner khởi động lại, thay vì coi đó là mất job.
  - `_set` xoá `wait`.
  - `_tick` gỡ timer của chính nó, để hẹn được lượt tiếp.
- Áp dụng cho WRITER, DIRECTOR, SOUND, PUBLISHER. Agent cảnh vẫn dùng hàng đợi `_fill` sẵn có.
- **Đã kiểm:** test thêm phần SOUND khi đủ agent. Kết quả `test_pipeline.py` OK 428 kiểm tra.
- **Lưu ý:** runner đang chạy code cũ. Code mới chỉ áp dụng sau khi khởi động lại runner, và chỉ khởi động lại khi không có job nào chạy.

## 2026-12-03 — Thumbnail AI chuyển từ CLIProxy sang Antigravity CLI (agy)
- Đã gỡ Gemini CLI (`npm uninstall -g @google/gemini-cli`), vì tài khoản cá nhân không còn đăng nhập được Gemini Code Assist. Antigravity CLI 1.5.19 (`~/.gemini/bin/agy.exe`) đã đăng nhập sẵn.
- `robo_runner/thumbgen.py` được viết lại: gọi `agy -p ... --output-format json --json-schema {image_path, prompt}` đúng một lần.
  - Agent tự xem 3 ảnh ref, viết prompt (giữ nguyên chữ tiêu đề tiếng Việt) rồi vẽ ảnh 9:16.
  - Ảnh nằm ở `~/.gemini/antigravity-cli/brain/<conversation_id>/`. Chỉ chấp nhận file trong thư mục đó, sau đó cắt về 9:16 và lưu PNG kèm `.txt` chứa prompt.
  - Không còn cần `CLIPROXY_API_KEY`.
- **Quyền:** chạy `--mode accept-edits --sandbox --add-dir thumb/`. **Không** dùng `--dangerously-skip-permissions` (bị chặn, cũng không cần).
- **Biến môi trường:**
  - `AGY_BIN`: đường dẫn agy;
  - `AGY_BRAIN`: thư mục brain;
  - `THUMB_AGY_MODEL`: thêm `--model` nếu đặt.
- **Đã kiểm:**
  - test bằng agy giả: `test_pipeline.py` báo OK 424 kiểm tra;
  - chạy thật cho `video_20261128_1658` ("BỐ NHẢY RỒI!") ra ảnh 768×1376 đẹp, sau khoảng 139 s.
- **Điểm yếu còn lại:** agy đôi khi trả kết quả trước khi subagent vẽ xong ảnh, hoặc gặp 503, nên lần chạy đầu thường hụt. Hiện thumbgen thử lại 1 lần sau 15 s. Có thể cải tiến bằng cách chờ hoặc poll file ảnh trong brain/<conv>.
- Hint "proxy key" trong server.py / robo.js giữ nguyên vì agent khác vẫn dùng proxy.

## 2026-12-02 — Look mới của Bá Thước vào bible Nhà Tũn
- Người dùng duyệt look mới. Trong `ROBO_ROOT/refs/series/nha_tun.json`, mục `tun` đổi `char` và `look`, các mục khác giữ nguyên.
  - **`char`:** quần 34509e, cổ áo trắng eef2f8, thắt lưng da, giày đỏ, bỏ túi áo.
  - **`look`:** đầu ×1.28, tóc 10 chóp 4 cạnh hai tông, thước bọc đồng có vạch đỏ và dây da chéo ngực, huy hiệu sao, kính lúp, vở xanh.
- Bản cũ được giữ ở `nha_tun.json.bak_20261202`. Đuôi file không phải `.json` nên `list_series` không đọc nó.
- Builder tham khảo `_ba_v2()` nằm ở `refs/series/builders/ba_thuoc.py`, ảnh so sánh ở `ba_thuoc_so_sanh.png`. Nhân vật dùng `char()` của lib nên shot dùng được; `props=False` cho tay thả tự nhiên.
- **Đã kiểm:**
  - bible qua `series.validate` (6 nhân vật);
  - chuỗi `char` của bible chạy được trong Blender headless.
- `robo_runner/series_seed/nha_tun.json` là bản seed cũ hơn (vẫn tên "Nhà Tũn"), nên không sửa.

## 2026-12-02 — Thử skill Blender: dựng lại Bá Thước và so sánh
- Đã cài bộ skill `arjun988/blender-skills` vào `~/.claude/skills`. Skill `godot-export` của pack đổi tên thành `blender-godot-export` để không đè skill sẵn có; `.mcp.json` của pack không cài.
- Dựng lại Bá Thước (con, series Nhà Tũn) theo skill character-artist, stylized-style và lookdev. Bản mới vẫn dùng `char()` nên ghép thẳng vào pipeline được.
  - **Đầu:** to hơn ×1.28 và nghiêng kiểu tò mò.
  - **Tóc:** chóp 4 cạnh hai tông (chân vàng đậm, đầu sáng) cộng một vệt highlight.
  - **Thước:** to hơn, đầu bọc đồng, vạch đỏ mỗi 5 ô, đeo bằng dây da chéo ngực.
  - **Đạo cụ:** kính lúp giơ ngang mắt, huy hiệu thám tử, vở bìa xanh kẹp nách.
  - **Màu:** cổ áo trắng làm khung cho mặt, giày đỏ làm điểm nhấn.
- Render so sánh bằng Blender headless trong studio 3 đèn, gồm mặt trước, góc 3/4, sau lưng và clay xám. Bản cũ có 39 mesh / 3.574 tam giác, bản mới 68 mesh / 5.558.
- Script và ảnh chỉ nằm trong scratchpad của phiên (`.../scratchpad/bathuoc/compare.py`, `bathuoc_so_sanh.png`). **Chưa sửa** bible `refs/series/nha_tun.json` hay project nào; việc đó chờ người dùng duyệt.

## 2026-12-02 — Tag trên thẻ ý tưởng không tràn nữa
- Thẻ gợi ý ý tưởng (bước Chọn ý tưởng) trước gộp dạng · kết · bối cảnh vào một badge `nowrap` nên tràn khỏi thẻ. Giờ mỗi nhãn là một chip riêng trong `.idea-tags` (flex-wrap), chip cũng được xuống dòng.
- Kiểm bằng thẻ giả trên DOM (project mới đang sinh ý tưởng): không phần tử nào vượt mép thẻ.

## 2026-12-02 — Giao diện studio đỏ/đen của Gemini + sửa nhỏ
- Gemini làm lại giao diện (`index.html`, `robo.css`, `robo.js`): danh sách project có ảnh đại diện và ô tìm, nút thu gọn cột trái, 8 tab đánh số 01–08, khung "Live Inspector" bên phải (MP4/Preview/Frame/Sheet + 4 ô KPI + trạng thái job).
- `robo_runner/projects.py`: `_project_thumb()` chỉ stat file ảnh có sẵn, `summary()` trả thêm `thumb`. Phải restart runner mới có ảnh (trước đó 404).
- Claude sửa thêm: thanh tab chuyển 4 cột theo container query khi khung giữa hẹp (hết cắt chữ ở 1440px); mobile đưa Inspector lên trên nội dung và kéo giãn đủ rộng; chữ tab nhỏ lại trên màn rất hẹp.
- Đã kiểm: 424 test OK, `node --check`, desktop 1440 và mobile 375 không tràn ngang.

## 2026-12-01 — Nút dùng màu trơn
- Người dùng thấy nút gradient quá sặc sỡ. Đã đổi nút chính trong `index.html` sang màu xanh chàm đặc `#4f5bd5` (hover `#5a66e0`, nhấn `#4651c4`) và bỏ quầng sáng tím.
- Quy tắc hover/active bọc trong `:where()` để không đè lên các nút có màu riêng như nút xoá, duyệt/loại, tab.

## 2026-12-01 — Làm mới giao diện (nhánh feature/ui-refresh)
- Đã merge các commit trước vào `main` (fast-forward, chưa push). Nhánh mới `feature/ui-refresh` tách từ `main`.
- `index.html`: thiết kế lại toàn bộ.
  - Font Be Vietnam Pro; token màu tối mới trong `:root` (surface-0..3, accent tím/xanh, gradient `--grad`, các cặp ok/warn/err/info).
  - App bar sticky có blur, logo và nav dạng pill. Hero có tiêu đề gradient.
  - Input có focus ring, nút primary gradient.
  - Responsive 640px và 400px.
- `robo.css`: dùng token thay cho mã hex.
  - Sidebar project sticky; project đang chọn có vạch gradient.
  - Tab dạng segmented control; thẻ shot hover nổi lên; badge pill có chấm.
  - Timeline các bước quy trình; dialog có nền blur.
  - Mobile: tab cuộn ngang, lưới shot 2 cột.
- `robo.js` không đổi.
- Đã kiểm tra trên trình duyệt ở 1440×900 và 375×812, trang không cuộn ngang. `node --check` OK, test_pipeline 424 OK.
- Không dùng ui-ux-pro-max vì là code bên thứ ba chưa kiểm chứng.

## 2026-12-01 — Giọng mặc định đổi sang Trúc Ly
- Người dùng yêu cầu đổi giọng mặc định từ giọng clone sang Trúc Ly. Đã sửa:
  - `pipeline.DEFAULT_VOICE = "Trúc Ly"`; server.py lấy default từ đây;
  - `robo.js`: draft mặc định `voice: "Trúc Ly"`, đưa Trúc Ly lên đầu danh sách chọn. "Giọng của tôi (clone)" vẫn chọn được trong form.
- Pipeline cũ không ghi voice cũng sẽ rơi về Trúc Ly.
- Test được sửa theo (424 OK). Runner đã restart (bdjkjkl66, /health OK).
- Không đụng app/main.py (app yt-translate vẫn ưu tiên giọng clone).

## 2026-12-01 — Video thử bộ máy quay: video_20261201_0542 "Hắt xì là bay"
- Chạy auto mode suggest dài 45 s, kết quả 55,7 s, 720×1280. File: `E:\Projects\robo-videos\video_20261201_0542\video_20261201_0542.mp4`, đã gửi cho người dùng. Chưa upload.
- DIRECTOR tự chọn 4 shot từ cam.py:
  - s01: `punch_in` (hook)
  - s19: `crane` (~37 s)
  - s20: `slowmo` cú hắt xì thứ 7 (~41 s, cao trào)
  - s22: `freeze` + `punch_in` lúc cắm đầu vào đống rơm (~44,5 s)
- Log render có "cam: warped 2 window(s)" và không có lỗi POST hook. Đã soi dải khung hình: cả 4 hiệu ứng đều thấy rõ, không vỡ hình.
- Pipeline dừng ở bước publish (auto không upload).

## 2026-12-01 — Đưa bộ máy quay điện ảnh (cam.py) vào khung project mới
- Người dùng duyệt A/B, chọn "Đưa vào khung".
- `robo_runner/templates/cam.py`: bản đã thử, thêm docstring cho module và từng hàm public (orbit, dolly_zoom, crane, punch_in, rack_focus, whip, slowmo, freeze), logic giữ nguyên.
- `scaffold.create` chép `cam.py` vào project mới, cạnh depth.py. build2.py không cần gắn gì: shot nào dùng thì tự `import cam`; slowmo/freeze tự đăng ký qua `lib.POST`.
- `pipeline.kit_catalogue` đưa thêm mục `## cam.py` vào agents/KITS.md (nếu project có cam.py), nên DIRECTOR và các agent cảnh thấy được chữ ký và mô tả hàm.
- `templates/director.md`: mỗi video chọn 2–4 shot đặc biệt (1 ở hook, còn lại ở cao trào hoặc punchline), ghi lời gọi `cam.…` với số thật vào cột Camera; slow-mo/freeze cần shot ≥ ~2.5 s có khoảnh khắc hành động rõ; brief_common phải dặn `import cam` và gọi slowmo/freeze trước `lib.shake`.
- test_pipeline: 424 OK (thêm kiểm tra: scaffold có cam.py, KITS.md có mục cam và không lộ hàm `_run`, director.md có quy tắc).
- Runner đã restart (task nền btvpoerlk) sau khi video_20261201_0435 render xong và dừng ở bước publish; /health OK. Từ giờ project mới có cam.py. Project cũ (kể cả 1951) không đổi.

## 2026-11-30 — Thử bộ máy quay điện ảnh (cam.py), A/B 4 shot
- Người dùng hỏi thêm shot kiểu điện ảnh (slow-motion…), chọn "Build and test". Mới làm trên **bản sao** video_20261129_1951 trong scratchpad (`cine_ab/tpl` = A, `cine_ab/tplB` = B). **Chưa** đưa vào template/scaffold, chưa sửa brief director.
- `cam.py` (bản lưu trong thư mục ghi chú chung `cine_ab/cam.py`, kèm 4 shot mẫu ở `cine_ab/cam_shots/`):
  - máy quay: `orbit`, `dolly_zoom` (lùi máy và tăng lens cùng lúc để nhân vật giữ cỡ, nền phình ra), `crane`; phụ trợ: `punch_in` (zoom giật), `rack_focus`, `whip` (lia nhanh ở cuối shot);
  - thời gian: `slowmo(f0,f1,a,b,speed)` và `freeze(f0,f1,f,n)` dời keyframe của mọi object trừ camera/`_tgt`/`_focus` trong cửa sổ shot (các mút giữ nguyên, nên độ dài shot và lời đọc không đổi; phần sau tự chạy nhanh để bắt kịp). Hai hàm này chạy hoãn qua `lib.POST`. Tắt bằng env `NOCAM=1`.
- 4 shot thử: s01 orbit 55°→8° r=8.5; s14 freeze 14 khung ở `fs+6` cùng punch-in 1.3×; s17 dolly zoom d 3.4→12, lens 20→70; s25 slowmo 0.4× đoạn `ta+5..ta+17`.
- build2 của bản sao có thêm chế độ `clips`: gỡ marker và render từng shot trong ONLY ở đoạn f0+10..f1-10. Chú ý: OUT phải là đường dẫn tuyệt đối, vì `../clipB` bị Blender ghi ra `C:\clipB`.
- Đã gửi `cam_ab.mp4`, 10.4 s, A|B ở 50%. Các bước tiếp theo nếu người dùng duyệt:
  - chép cam.py vào `robo_runner/templates/` và để scaffold chép vào project mới như depth.py;
  - thêm mục cam vào agents/API.md hoặc brief director: 2–4 shot đặc biệt mỗi video, ở hook và cao trào;
  - test: chép file và import thử.

## 2026-11-30 — Đưa sương xa mức E vào khung project mới

Người dùng chọn mức E.
- **File mới** `robo_runner/templates/depth.py`, mức E cố định:
  - mist từ 6 m, đậm nhất ở 60 m, kiểu quadratic;
  - độ trộn sương 0.75 ban ngày, 0.45 ban đêm (dùng NIGHTS từ kit_n);
  - DOF f/5.6 lấy nét vào `<shot>_tgt`; shot đã tự bật DOF thì giữ nguyên.
  - Màu, đèn và ống kính không đổi.
  - Tắt hiệu ứng bằng env `NODEPTH=1`.
- **`scaffold.create`:**
  - chép `depth.py` vào project;
  - `_add_depth()` chèn `import depth; depth.pre()` sau `render_setup(RES)` và `depth.post(SHOTS)` sau `SHOTS.sort(...)`;
  - nếu project mẫu thiếu 2 dòng đó thì báo `ProjectError`.
  - Project mẫu `khong_trong_luc` **không bị sửa**.
- **Test:**
  - `test_pipeline.py`: fixture build2 thêm 2 dòng mốc, test mới cho depth.py, chỗ chèn, idempotent và lỗi khi thiếu mốc. Kết quả 421 OK; chạy cần `PYTHONIOENCODING=utf-8`.
  - Render thật: dựng build2 gốc của video_20261129_1951 qua `_add_depth`, 5 shot, 50 %, mất 36 s. Pixel trùng ảnh E (PSNR inf, riêng s20 105 dB).
- **Chưa làm:**
  - Project đã có (kể cả video thi 1951) không tự có sương, vì chỉ project tạo mới mới được gắn.
  - Chưa xem sương khi máy quay chuyển động và chưa xem ở độ phân giải đầy đủ.
- **Runner:** đã restart lúc không có job, nên từ giờ project mới tạo ra có sẵn sương.

---

## 2026-11-30 — Tăng sương cho bản C: thêm 2 mức D, E

Người dùng yêu cầu "Tăng sương thêm". Vẫn chạy trên bản copy, 5 shot, test 50 %. Template và video thi chưa đổi.
- `depth.py` giờ đọc env `HAZE_DAY_AMT`, `HAZE_NIGHT_AMT`, `MIST_START`, `MIST_DEPTH`. Mặc định vẫn là giá trị của C (0.35 / 0.25 / 10 / 110).
- **D (vừa):** 0.55 / 0.35 / 8 / 80, render 40 s.
- **E (đậm):** 0.75 / 0.45 / 6 / 60, render 38 s.
- **Kết quả:** sương rõ dần ở cây xa (s01, s06, s17). Ở E, nền xa ngả trắng xanh nhưng chủ thể vẫn rõ. Ban đêm (s20, s25) gần như không đổi.
- Ảnh `cde_compare.png` (hàng C/D/E) đã gửi cho người dùng. Bản copy kèm `depth.py` nằm ở thư mục ghi chú chung `cine_ab/`.
- **Chờ người dùng:** chọn mức nào, có đưa vào template hay không.

---

## 2026-11-30 — A/B thử chất lượng "điện ảnh" (video_20261129_1951)

Thử trên **bản copy** (project gốc không đổi), 5 shot s01, s06, s17, s20, s25, test 50 %.
- **Preset:** `cine.py`, gọi từ build2 khi có env `CINE=1`. Bản lưu kèm ảnh so sánh nằm ở thư mục ghi chú chung `cine_ab/`.
  - **pre:** AgX 'AgX - Punchy' + exposure 0.35; nắng chiều thấp màu cam (energy 5.6); TAA 48; raytracing + fast GI; motion blur.
  - **post:**
    - fill xanh lạnh, tắt ở các đoạn NIGHTS;
    - compositor `SC.compositing_node_group`: sương bằng mist pass (key giảm về đêm), bloom (Glare), vignette, saturation 1.25;
    - camera override theo shot (ống kính 18–80 mm, góc thấp, DOF f/1.6–4).
- **Bẫy Blender 5.1:** world volume (Principled Volume nối vào World Output) làm EEVEE tối đen mọi thứ trừ vật phát sáng, density nào cũng vậy, kể cả khi tắt volumetric shadows. Phải dùng mist pass trong compositor thay thế.
- **Thời gian:** A 36 s, B 40 s cho cả lần build + 5 frame. Chênh lệch nhỏ ở test 50 %.
- **Kết quả:**
  - Ban đêm đẹp hơn rõ: đèn lồng có bloom và chiều sâu.
  - Ban ngày có sương và DOF nhưng AgX đẩy hồng thành tím, trời xám tím hơn.
  - s17 dùng 80 mm bị cắt đỉnh đầu.
- Chưa đưa vào template; chờ người dùng chọn.
- **Người dùng chốt:** không đổi màu, không đổi ống kính; chỉ thêm độ xa gần và sương nhẹ ở xa. Đã làm bản **C** (`depth.py`, env `DEPTH=1`, lưu ở `cine_ab/` trong thư mục ghi chú chung), giữ nguyên Standard view, đèn và camera gốc. Bản C thêm:
  - sương bằng mist pass (start 10, depth 110, quadratic), pha 35 % màu chân trời 'd8f3ff' ban ngày, 25 % xanh đậm ban đêm;
  - DOF f/5.6 lấy nét vào target empty của mỗi shot (bỏ qua shot đã có DOF riêng).
  - **Thời gian:** 36 s, bằng bản A. Hiệu ứng nhẹ, thấy rõ ở cây xa và hậu cảnh s17.

---

## 2026-11-29 — Video thi: "Công viên cấm leo trèo" (video_20261129_1951)

Video cho cuộc thi làm video với ChatGPT/Gemini. Ý tưởng hoàn toàn mới, không dùng lại chuyện "lén ăn rau".
- **Thông số:** 67,1 s, 720×1280, 32 shot, giọng giong-cua-toi.
- **File:** `E:\Projects\robo-videos\video_20261129_1951\video_20261129_1951.mp4`.
- **Cốt truyện:** thế giới cấm trẻ con leo trèo. Bin trốn bảo vệ 3 lần (giả quả xoài, giả biển cấm rẽ, giả bướu voi) và bị phạt ngồi ghế đá dưới cây cao nhất. Đêm Trung thu chỉ có Bin trèo được để gỡ đèn lồng. Hôm sau biển đổi thành "trẻ con được leo trèo, người lớn cấm ngồi ghế đá".
- **Câu hỏi cuối:** "bạn sẽ cấm ai?", và cảnh cuối nối vòng về cảnh đầu (s32 → s01).
- **Sửa tay sau bước test:**
  - s01: Bin chuyển sang ôm phía +X thân cây, ngay dưới biển "TRẺ CON KHÔNG ĐƯỢC LEO TRÈO". Camera đổi thành (ox+1.9,-5.2,3.0)→(ox+2.1,-4.4,2.8), target (ox+2.4,6,3.3)→(ox+2.4,6,3.0), 24 mm.
  - s32: đổi theo (rotz R(-90), đầu R(70), cam_start = p1 của s01).
  - Lý do: lúc đầu Bin quá nhỏ cạnh thân cây. Kéo camera gần thì lại mất biển cấm.
- **Bản soạn đăng:** đã có trong `publish.json` (tiêu đề, mô tả, pinned comment đố số đèn lồng là 30). Không có #roblox. **Chưa upload YouTube.**

---

## 2026-11-29 — Video mới ít view: có phải do bỏ tag #roblox?

Số liệu lấy từ Studio lúc 17h ngày 29/11, gồm 11 Shorts từ 24/11 đến 29/11.

| Ngày | Video | #roblox | Views | Ở lại xem | Sub |
|---|---|---|---|---|---|
| 24 | Mưa dưa | không | 27,7K | 75,2% | +14 |
| 24 | Mất trọng lực | không | 19,9K | 81,1% | +8 |
| 25 | Chơi game không được học | có | 108,6K | 76,8% | +171 |
| 26 | Bỏ phiếu thời tiết | có | 27,6K | 74,4% | +20 |
| 26 | Thú cưng nói thật | có | 23,0K | 80,3% | +16 |
| 27 | 100 chữ mỗi ngày | có | 17,3K | 74,5% | +11 |
| 27 | Làng siêu anh hùng | có | 11,9K | 70,8% | +6 |
| 28 | Chấm bằng cân | không | 19,4K | 71,9% | +9 |
| 28 | Quả trứng cuối cùng | không | 5,0K | 66,4% | +2 |
| 29 | Đi đánh cầu lông | không | 8,3K | 80,0% | +5 |
| 29 | Bá Thước #1 | không | 2,3K (mới vài giờ) | 62,4% | — |

**Kết luận: không phải do tag.**
- Video không có tag vẫn đạt mức tương đương (Mưa dưa 27,7K, Chấm bằng cân 19,4K), còn video có tag vẫn có lúc thấp (Làng siêu anh hùng 11,9K).
- Search chỉ chiếm 3–4% lượt xem ở mọi video, và **không có từ khoá tìm kiếm nào chứa "roblox"** (từ khoá hay gặp: rô tới chơi, hiha).
- Số sub "giảm" thực ra là do "Chơi game không được học" là ngoại lệ (+171). Các video khác thường chỉ +5 đến +20.
- Yếu tố đi cùng view tốt là **tỉ lệ ở lại xem** (khoảng 74% trở lên) và **chủ đề xoay quanh trẻ em hoặc thế giới kỳ ảo**.
- Các video gần đây chuyển sang chuyện vợ chồng và phụ huynh (cầu lông, quả trứng, Bá Thước), trong khi khán giả chủ yếu là trẻ em xem trên TV.

## 2026-11-29 — Số liệu Studio của "Chơi game không được học" (Tjui2Py-4kg)

Đọc trực tiếp YouTube Studio qua Chrome của người dùng, chỉ đọc, không sửa gì. Số liệu lấy chiều 29/11, sau khoảng 3,8 ngày kể từ lúc đăng.

- **Lượt xem:** 113,6K, trong đó 81,3K đến trong 48 giờ gần nhất. Engaged views 62,5K. Watch time 1,0K giờ. +171 người đăng ký.
- **Giữ chân người xem:**
  - 76,8% ở lại xem (23,2% vuốt qua);
  - thời lượng xem trung bình 0:50 trên 1:03 (79%), còn 81,1% ở giây 30;
  - đường giữ chân đầu video vượt 100% (có xem lại). Có một cú rơi ở giây cuối cùng.
- **Tương tác thấp:** 613 like (khoảng 0,5% lượt xem), 0 share.
- **Nguồn xem:** Shorts feed 95,8%, search 3,6%. Từ khoá tìm kiếm là các kênh thiếu nhi khác ("rô tới chơi", "hiha", "mukbang").
- **Khán giả:**
  - 72% người xem mới, 27% xem thỉnh thoảng, 0% xem thường xuyên;
  - 0% watch time đến từ người đã đăng ký;
  - theo thiết bị (watch time): điện thoại 46,6%, **TV 40,2% (co-view 1,59)**, tablet 6,8%;
  - tuổi tài khoản 25–44 chiếm 75%, nam 54%;
  - Việt Nam 53% (phần còn lại không rõ).
  - Suy ra: phần lớn là trẻ em xem bằng tài khoản của bố mẹ, nhiều nhà xem trên TV. Điều này giải thích like và share thấp.
- **Gợi ý:**
  - làm series để giữ người xem quay lại;
  - làm đoạn kết nối vòng về đầu (bỏ cú rơi cuối) để tăng xem lại;
  - hình to, giọng rõ để hợp xem trên TV;
  - kêu gọi bình luận bằng câu đố thay vì xin like.

## 2026-11-29 — Nút xoá video trong danh sách Robo Studio (xoá hẳn)

- **Cách dùng:** mỗi dòng trong danh sách project có nút 🗑. Bấm nút sẽ hiện hộp xác nhận "XOÁ HẲN", OK là xong.
- **Xoá vĩnh viễn**, không lấy lại được (theo yêu cầu người dùng; bản đầu chuyển vào `.trash` đã bỏ). Bị xoá cả `robo-videos/<p>` lẫn `output/robo/<p>`.
- **Cách xoá:** đổi tên thư mục sang `.xoa_<p>_<giờ>` dưới khoá, rồi mới `rmtree` (có gỡ cờ chỉ-đọc).
  - Nếu file đang mở làm việc xoá dở, phần sót nằm ở thư mục bắt đầu bằng dấu chấm, không hiện trong danh sách.
  - UI hiện cảnh báo kèm đường dẫn phần sót.
- **Từ chối xoá khi:**
  - project được bảo vệ (demo, mua_dua, khong_trong_luc, mẫu);
  - project đang có job chạy, hoặc quy trình đang ở trạng thái running. Phần kiểm này nằm dưới `pipeline._LOCK`.
- **Code:**
  - `robo_runner/remove.py` (mới);
  - route `DELETE /projects/{p}` ở runner và proxy tương ứng ở `app/robo.py`;
  - nút, hàm `deleteProject` và CSS `.robo-del` trong `robo.js` / `robo.css`.
- **Test:** thêm 13 kiểm tra; tổng 418 kiểm tra đều qua.
- **Thử thật:**
  - Đã tạo project thử `video_20261129_1535`, xoá bằng UI, rồi xác nhận cả hai thư mục đã mất và không sót `.xoa_*`.
  - Đã dọn thư mục `.trash` cũ, trong đó chỉ có project thử `video_20261129_1525`.
  - Gọi xoá demo hoặc mua_dua đều bị từ chối.
- **Lưu ý vận hành:**
  - Trình tự reload của container `topic-video-app-1` từng chết vì lỗi `OSError: Cannot allocate memory` khi quét `app/__pycache__`, nên sửa `app/` không được nạp lại. Đã `docker restart` container.
  - Nếu sửa `app/` mà API trả 405 hoặc dùng code cũ, xem `docker logs` rồi restart container.

## 2026-11-29 — Chuyện nhà Bá Thước #2 "Mua rau bằng lời khen"

- Project `video_20261129_1331`: series `nha_tun`, tập 2, chế độ suggest, auto, giọng giong-cua-toi.
- Chạy từ 13:31 đến 15:08. Kết quả: mp4 720×1280, dài 49,5 s.
- publish.json:
  - tiêu đề "Mua rau bằng lời khen 🍅 | Chuyện nhà Bá Thước #2";
  - có #chuyennhabathuoc, pinned_comment, playlist.
- Bộ đếm bible đã lên 3. Chưa upload YouTube.
- Lưu ý: kịch bản vẫn mở bằng "Thế giới ở chiều không gian này" (xem mục phân tích bên dưới).

## 2026-11-29 — Phân tích video ăn khách "Chơi game không được học"

- Video `Tjui2Py-4kg`, project `choi_game_thay_hoc`, đăng ngày 25/11, dài 62 s.
- Số liệu công khai lấy ngày 29/11 từ trang kênh (chưa có số giữ chân hay số sub theo video, vì trình duyệt tích hợp chưa đăng nhập Studio):
  - Chơi game: 99,6K view, 571 like (0,57%), 6 bình luận.
  - Các video khác: Mưa dưa 27,7K; Bỏ phiếu thời tiết 27,3K; Thú cưng 22,7K; Trọng lực 19,9K; Chấm bằng cân 17,9K; 100 chữ 16,3K; Siêu anh hùng 11,2K; Cầu lông 5,0K; Quả trứng 4,4K; Bá Thước #1 1,0K (mới đăng vài giờ).
  - Mưa dưa và Trọng lực đăng sớm hơn nhưng chỉ bằng khoảng 1/4, nên chênh lệch không phải do tuổi video.
- Điểm khác biệt chính:
  - Có một nhân vật trẻ con với mong muốn bị cấm (lén học). Các video "nếu thì sao" khác chỉ là cả làng cùng chịu một luật lạ.
  - Đề tài game và học là đúng đời sống khán giả nhỏ tuổi xem Roblox.
  - Có ba lần suýt bị bắt (cô giáo, mẹ, bố).
  - Cao trào là phép tính 7×8 mà người xem tự trả lời được trước nhân vật.
  - Tiêu đề thật ngắn, 5 chữ, đặt xung đột lên trước. Câu mở vào luật ngay, không có câu dạo "Thế giới ở chiều không gian này".
- Phát hiện: `writer_ideas.md:14` và `writer_script.md:23` đang bắt mọi tập neu_thi_sao mở bằng "Thế giới ở chiều không gian này,", nên các tập gần đây đều mở giống hệt nhau.
- Gợi ý (chưa sửa code): bỏ câu mở bắt buộc; công thức mới là "nhân vật trẻ con + điều bị cấm + 3 lần suýt bị bắt + câu đố người xem giải được"; làm phần 2 của Chơi game.

## 2026-11-29 — Làm lại "Chuyện nhà Bá Thước #1" (tên và tạo hình mới)

- Project mới: `video_20261129_1121`, series `nha_tun`, tập 1. Chạy chế độ idea (ý tưởng cũ, đổi Tũn thành Bá Thước), duyệt kịch bản tay rồi bật auto.
  - Chạy từ 11:21 đến 13:19, riêng bước scenes khoảng 1 giờ 26 phút.
  - Kết quả: mp4 720×1280, dài 48,9 s.
- Kịch bản do WRITER viết lại: giữ cốt truyện bài tập về nhà, Bố có tính cách mới ("trùm cuối", bút chì khổng lồ tự chế mắc vào quạt trần).
- publish.json:
  - tiêu đề "… | Chuyện nhà Bá Thước #1";
  - hashtag #chuyennhabathuoc;
  - có pinned_comment, playlist "Chuyện nhà Bá Thước".
  - Chưa upload YouTube.
- Để lấy được số tập 1:
  - story.json của tập cũ `video_20261128_2106` đổi `series` thành `series_old` và có thêm `note`. Project cũ không bị xoá.
  - Bộ đếm bible tạm đặt về 1. Publish xong, `bump(1)` đưa lại về 2 (đã kiểm tra).
- Repo không đổi code.

## 2026-11-29 — Series đổi tên thành "Chuyện nhà Bá Thước", gia đình đổi tạo hình

- **Bible** `ROBO_ROOT/refs/series/nha_tun.json`. Key nội bộ vẫn là `nha_tun`, để tập #1 và bộ đếm không bị mất liên kết.
  - `title` mới: "Chuyện nhà Bá Thước". Con trai Tũn đổi tên thành **Bá Thước** ở mọi chỗ (key `tun` giữ nguyên).
  - Bố, Mẹ và Bá Thước lấy tạo hình từ video quả trứng `video_20261128_1303`:
    - Bố: đồ đen, tóc bạc dài tới gót, khoác chăn làm áo choàng;
    - Mẹ: đồ hồng, bím tóc nâu, váy và nơ hồng to;
    - Bá Thước: áo xanh đen, tóc vàng dựng, thước kẻ khổng lồ đeo sau lưng.
  - Các chi tiết thêm của từng nhân vật nằm trong `look`.
  - Gag lặp lại sửa cho khớp tạo hình mới. Số tập kế tiếp vẫn là #2.
- **Bản sao lưu** nằm trong scratchpad của phiên (`nha_tun.backup.json` và `nha_tun.before_rename.json`).
- **Code:** `series.hashtag()` sinh hashtag từ tiêu đề (`#chuyennhabathuoc`). Block PUBLISHER yêu cầu dùng hashtag này. Test qua 413 kiểm tra.
- `series_seed/nha_tun.json` (bản mẫu dùng cho ROBO_ROOT mới) vẫn là bản Nhà Tũn cũ, vì test đang dựa vào nó.
- Tập #1 đã render vẫn mang tên và tạo hình cũ.

---

## 2026-11-28 — Chạy thử thật: Short "Nhà Tũn #1" (auto)

- Project `video_20261128_2106`:
  - form `neu_thi_sao`, ending `vong_lap`, setting `truong`, series `nha_tun`, tập 1.
  - Chạy auto đủ 10 bước (ideas → publish), không lỗi.
- Kết quả `video_20261128_2106.mp4`: 48,2 s, 720×1280, 30 fps, có audio, 15,7 MB.
  - Contact sheet có 22 shot. Bố, mẹ, Tũn và cô giáo đúng tạo hình trong bible.
- **Draft publish** (`output/robo/video_20261128_2106/publish.json`):
  - tiêu đề "Con giao bài tập về nhà, bố mẹ phải nộp 📝 | Nhà Tũn #1";
  - có `pinned_comment`, `playlist` "Nhà Tũn" và #shorts.
  - Bộ đếm series đã lên tập 2.
  - **Chưa upload YouTube.**
- **Cần lưu ý:** kịch bản vẫn mở đầu bằng câu công thức "Thế giới ở chiều không gian này…". Câu mở bị lặp lại, có thể cần cấm trong brief series.
- **Chưa chạy thật:** ghép tập, tập dài 16:9.

---

## 2026-11-28 — Giai đoạn 2: series "Nhà Tũn", ghép tập, tập dài 16:9

Branch `feature/robo-shorts-formula`, mỗi bước một commit: e2298cb → 3e2fec8 → e1becb2 → 87918ac → f25e82e. Chưa push, chưa merge.

1. **Series bible.** Bible ở `ROBO_ROOT/refs/series/nha_tun.json`. Module `robo_runner/series.py` lo load/save/validate và bộ đếm tập. Có API `/series` và nút "Series" trong UI để sửa bible dạng JSON.
2. **Form và pipeline.** Form có ô chọn Series, loại trừ với ô vibe.
   - story.json ghi `series` và `episode`.
   - Brief WRITER, DIRECTOR và PUBLISHER có thêm block series: cast cố định, lời gọi `char()` chép nguyên, gag và bối cảnh.
   - Video series tắt luật xoay vòng setting. Khi so trùng, tên nhân vật được lọc khỏi văn bản trước.
   - Số tập chỉ tăng khi bước publish xong.
3. **Publish.** Thêm `pinned_comment` và `playlist` vào draft, tab Đăng và publish.md. Vẫn không tự upload YouTube.
4. **Ghép tập** (`robo_runner/compilation.py`, giao diện nằm trong màn Series).
   - Chọn 2–10 tập đã có mp4. Kết quả lưu ở `output/robo/comp_<series>_<giờ>/comp_….mp4`, khung 1280×720.
   - Mỗi tập có thẻ tiêu đề 2 s. Video dọc đặt giữa nền blur, audio qua loudnorm.
   - Mô tả có sẵn mốc chương. Chỉ nhận tên project hợp lệ, không có tham số lệnh tự do.
5. **Tập dài.** Form có thêm nút chọn "Shorts / Tập dài 3–5 phút" (180–300 s, mặc định 240 s).
   - `make_wide` sửa **bản sao trong project** (template không bị đụng):
     - `lib.py`: độ phân giải đổi sang 1280×720;
     - `make_captions.py`: PlayRes 960×540, cỡ chữ 48, `pos(480,450)`.
   - Nếu lib.py không có dòng độ phân giải 720×1280 thì từ chối ngay từ lúc start, trước khi chạy agent.
   - Brief có block "OVERRIDES — LONG EPISODE":
     - WRITER viết 3 hồi, chia 3–5 chương, mỗi chương có punchline riêng;
     - DIRECTOR dựng cho khung ngang và chia shot theo chương;
     - PUBLISHER không dùng #shorts và tạo mốc chương từ words.json.
   - `n_shots = dur/3.5` (240 s ra khoảng 69 shot).
- Test: `robo_runner/test_pipeline.py` qua 412 kiểm tra. `node --check app/static/robo.js` OK.
- **Chưa chạy thật:**
  - ~~một Short "Nhà Tũn #1" chạy auto~~ (đã chạy, xem mục trên);
  - ghép thật từ các tập có sẵn;
  - một tập dài khoảng 3 phút: cần kiểm tra khung 16:9, phụ đề và thời gian render (ước khoảng 2–3 giờ).
- Thumbnail của tập dài vẫn theo luồng cũ, chưa kiểm tra tỉ lệ 16:9.

---

## 2026-11-28 — Kịch bản "bố đi đánh cầu lông" (lấy cảm hứng từ một bài Facebook)

- User gửi một bài Facebook gồm 6 ảnh chụp tin nhắn: người lạ báo chị sắp cưới rằng chồng sắp cưới nói dối đi đá banh; hoá ra anh ấy đang lén học hát để tặng chị ở tiệc cưới, nhưng hát lạc tông quá nên cô giáo phải nhắn chị tới cứu.
- Chỉ mượn khuôn "tưởng ngoại tình, hoá ra chuẩn bị bất ngờ nhưng làm dở". Mọi chi tiết, thoại và tên đều mới: bố nói dối đi cầu lông, lén học nhảy để tặng mẹ ngày kỷ niệm cưới.
- File: `docs/robo_scripts/bo_di_cau_long.txt` (16 câu, checker OK, khoảng 50 s).
- **Đã dựng xong video `video_20261128_1658`**: mp4 dài 58.9 s, 720x1280, nặng 23.7 MB. Có 8 cảnh, render xong lúc 18:30. Không shot nào lỗi, không có cảnh báo tự động. Đã có bản soạn đăng (`publish_draft.json`) nhưng chưa xuất publish.md và chưa đăng.
- **Trục trặc gặp phải:**
  - Ở cổng duyệt kịch bản, runner báo "trùng lặp 100%" với `video_20261128_1654`. Project 1654 có cùng ý tưởng và cùng kịch bản, đang đứng chờ ở approve_script, chưa xoá.
  - Bật auto ở cổng thì runner tự cho WRITER viết lại kịch bản để tránh trùng.
  - Cách đã làm: huỷ, tắt auto, chạy lại bước script (WRITER vẫn chép nguyên văn), duyệt tay rồi mới bật auto.
- **Lưu ý cho lần sau:** khi đưa sẵn kịch bản vào project, nên duyệt tay trước rồi mới bật auto.
- **Lệch nhỏ khi xem contact sheet:** quần bố màu hồng thay vì quần bó tím; màu áo mẹ đổi giữa hồng và đỏ.

---

## 2026-11-28 — Chế vibe "na ná" nhân vật + tự dọn frames/ sau khi ghép

**Nới luật tạo hình che_vibe.** Nhân vật có thể là bản biếm hoạ khối gợi nhớ nhân vật gốc.
- WRITER ghi `look` vào story.json: vai (tên tiếng Việt, không phải tên nguồn) kèm tối đa 3 nét chung, như tóc, màu áo chính, đạo cụ to quá cỡ. Giới hạn 6 vai.
- DIRECTOR nhận danh sách nét này. Vẫn cấm hoa văn trang phục, biểu tượng, logo, bản sao vũ khí hay mặt nạ, thoại và nhạc.
- Có thể diễn lại các nhịp của cảnh nổi tiếng rồi bẻ thành hài.

**Video thử `video_20261128_1303`** (cảnh "cô gái hiền bị phản diện tóc bạc lao xuống", chuyển thành cảnh nhà bếp giành quả trứng cuối).
- Video 47,6 s. Không có cảnh báo, không phải viết lại lần nào, không lọt tên nguồn ở kịch bản hay bản soạn đăng.
- Các nét gợi nhớ hiện rõ trên hình: mẹ thắt nơ hồng, bố tóc bạc khoác chăn đen cầm vợt muỗi dài, Tũn tóc vàng dựng nhọn.
- `video_20261128_1251` (bản đã huỷ theo luật cũ) vẫn còn thư mục, chưa xoá.

**Tự dọn frames/** (`robo_runner/frames_gc.py`).
- Khi pipeline xong, ảnh PNG trong `frames/` được thu thành `frames_small/NNNN.jpg` (rộng 540, khoảng 60–170 MB) rồi xoá PNG.
- Chỉ dọn khi mp4 mới hơn mọi khung hình và không có job full hay compose đang chạy. Tắt bằng `ROBO_KEEP_FRAMES=1`.
- Tab Đăng (chọn ảnh ref, `publish.make_refs`) tự dùng ảnh nhỏ khi PNG không còn. Muốn ghép lại mp4 thì phải render full lại.
- Đã dọn một lần 11 video cũ, lấy lại khoảng 20 GB. Bỏ qua demo, mua_dua, khong_trong_luc.

Test: 351 kiểm tra đều qua.

## 2026-11-28 — Hình thức mới `che_vibe` (chế vibe / parody không nêu tên)

Form tạo video có thêm 2 ô, đều không bắt buộc:
- "Nguồn cảm hứng chế vibe": sự kiện viral, cảnh game hay phim. Chỉ WRITER đọc riêng.
- "Tên cần giấu": các tên phân cách bằng dấu phẩy.

Khi ô nguồn cảm hứng có nội dung:
- Cả 5 ý đều dùng `che_vibe`.
- WRITER dùng template riêng `writer_ideas_vibe.md`. Nó chọn 2–3 dấu hiệu nhận ra vibe của nguồn rồi dựng lại bằng nhân vật khối gốc. Chỉ chế các khuôn chung (trope), không chép thoại, nhạc hay thiết kế đặc trưng.
- Câu mở là tình huống quen thuộc, **không** dùng "Thế giới ở chiều không gian này,". Có cảnh báo nếu lỡ dùng.
- Danh sách tên bị cấm gồm "Tên cần giấu", các cụm trong ngoặc kép ở ô nguồn, và trường `avoid` mà WRITER ghi vào story.json.
  - Ý tưởng và kịch bản nhắc tên cấm thì có cảnh báo, và chế độ tự động sẽ viết lại.
  - Bản soạn đăng (tiêu đề, mô tả, tag) nhắc tên cấm thì PUBLISHER tự viết lại 1 lần. Nếu vẫn còn tên thì để lại cảnh báo ở tab Đăng.
  - Phép so khớp bỏ dấu và không phân biệt hoa thường.
- DIRECTOR và PUBLISHER có thêm mục nhắc không dựng lại thiết kế đặc trưng và không nêu tên nguồn.
- Không điền ô nguồn thì quy trình chạy như cũ (che_vibe không vào danh sách form bắt buộc).

Test: 337 kiểm tra đều qua. Đã khởi động lại runner. Chưa chạy video thật nào với che_vibe.

---

## 2026-11-28 — Video thử với luật câu mở mới: `video_20261128_0858`

Làm qua UI robo (Chrome), nút "Chạy tự động tới cuối" ngay từ đầu: AI tự nghĩ ý, tự chọn ý 1, tự duyệt. Chạy 08:58–09:37, không phải can thiệp tay.

### Kết quả
- Ý: "Để lát nữa thì to gấp đôi" (`neu_thi_sao`, bối cảnh nhà). Kịch bản 16 câu.
- Câu mở: "Thế giới ở chiều không gian này, việc nhà bị hẹn lát nữa sẽ to gấp đôi."
  - Giữ đúng câu đặc trưng.
  - Phần sau khác hẳn các câu mở trước (bài kiểm tra / thời tiết / một trăm chữ).
- Không phải viết lại: state không có `dup_rewrites` hay `auto_warnings`, nên chưa thấy nhánh tự sửa chạy thật.
- Câu kết là cú lật riêng (bố hoãn kể chuyện → câu chuyện phình gấp đôi), không dùng khuôn kết cũ.
- Tiêu đề: "Cứ nói “để lát nữa” là việc nhà to gấp đôi 🍽️". Tag không có từ hướng trẻ em.
- mp4 720×1280, 30 fps, h264 + aac, **48,7 s**. Đã xem 3 khung hình: phòng khách, mèo to bằng tủ lạnh, cảnh kết.

### Ghi chú
- Độ dài lại vượt mục tiêu 40 s khoảng 20%, giống video trước. Lệch ước tính trong `scripttext.py` vẫn chưa sửa.
- Người dùng hỏi thêm về kiểu `che_vibe`: chế lại vibe một sự kiện viral, hoặc trope game / phim, mà không nêu tên nguồn. Đang chờ người dùng đồng ý trước khi làm.
- Chưa đăng YouTube.

---

## 2026-11-28 — Giữ câu mở đặc trưng; chế độ tự động tự sửa thay vì dừng

Người dùng muốn **giữ** câu "Thế giới ở chiều không gian này," làm câu đặc trưng của kênh, vì vậy hoàn tác phần "bỏ câu mở" của commit `67714f0` (xem mục dưới).

### Câu mở
- Kiểu `neu_thi_sao` luôn mở đúng nguyên văn câu đặc trưng. Các kiểu khác không dùng câu này.
- `pipeline.SIGNATURE`: lưu câu đặc trưng.
- `opening_clash(first, previous, form)`:
  - Không tính câu đặc trưng là lặp. Chỉ so 3 từ ngay **sau** câu đặc trưng với câu mở của 8 video gần nhất.
  - Kịch bản `neu_thi_sao` thiếu câu đặc trưng thì bị bắt lỗi.
- Brief WRITER: giữ câu đặc trưng nguyên văn, phần sau phải mới. Biến `$openlines` vẫn liệt kê câu mở của 8 video gần nhất.

### Chế độ tự động
- Khi `script_warnings` có cảnh báo (kịch bản giống video cũ, câu mở trùng hoặc thiếu câu đặc trưng), pipeline cho WRITER viết lại kèm lý do cụ thể, tối đa `DUP_REWRITES = 2` lần (trước đây là 1).
- Hết lượt mà vẫn còn cảnh báo thì **chạy tiếp, không dừng**. Cảnh báo được lưu ở `state["auto_warnings"]`.
- Kịch bản có lỗi định dạng hay độ dài (`script_problems`) vẫn dừng như cũ.

### Đã kiểm
- `test_pipeline.py`: OK 306 checks. Fixture `GOOD3` mở bằng câu đặc trưng. Test `da2` kiểm việc viết lại 2 lần rồi chạy tiếp.
- Runner đã khởi động lại khi không có job nào chạy.

### Chưa kiểm
- Chưa chạy video thật.
- UI chưa hiện `auto_warnings`; hiện chỉ xem được trong state.

---

## 2026-11-28 — (Đã hoàn tác một phần) Bỏ câu mở cố định "Thế giới ở chiều không gian này,"

Người dùng chỉ ra rằng video thử vẫn mở bằng câu khuôn của series. Câu khuôn lặp ở mọi video là dấu hiệu "nội dung lặp lại", nên bỏ.

### Đã sửa
- `pipeline.FORMS["neu_thi_sao"]`: câu đầu nêu luật lạ bằng lời riêng của từng video, không còn câu mở cố định.
- `writer_ideas.md` và `writer_script.md`:
  - Cấm dùng câu mở cũ (đánh dấu "retired").
  - Luật NO HOUSE TEMPLATE không còn ngoại lệ cho câu mở.
- Thêm `recent_openlines()`: lấy câu mở của 8 video gần nhất, đưa vào brief WRITER qua biến `$openlines`. WRITER không được mở trùng 3 từ đầu hay cùng khuôn câu với các câu này.
- Thêm `opening_clash()` và nối vào `script_warnings()`:
  - Câu mở cũ, hoặc câu mở trùng 3 từ đầu với video gần đây, sẽ bị cảnh báo.
  - Ở chế độ tự động, pipeline dừng ở cổng duyệt kịch bản khi có cảnh báo này.

### Đã kiểm
- `test_pipeline.py`: OK 302 checks.
- Runner đã khởi động lại khi không có job nào chạy.

### Chưa kiểm
- Chưa chạy video thật với luật mới.
- Video `video_20261128_0101` vẫn mang câu mở cũ. Video này chưa đăng.

---

## 2026-11-28 — Video thử với brief mới: `video_20261128_0101`

Làm qua UI robo (Chrome): AutoGen 5 ý → chọn ý → viết kịch bản → "Chạy tự động tới cuối". Chạy 01:01–01:48, không phải can thiệp tay.

### Kết quả
- Ý chọn: "Bài kiểm tra chấm bằng cân", `neu_thi_sao` · `dao_luat` · bối cảnh `truong`.
- 5 ý AutoGen có bối cảnh khác nhau: truong, nha, cho, xom, cong_vien. UI hiện badge bối cảnh.
- Kịch bản 14 câu. Câu mở dùng công thức series. Câu kết là cú lật riêng ("…thầy quên mang giáo án"), không dùng vòng lặp ép buộc.
- Tiêu đề: "Bài kiểm tra chấm bằng cân, càng nặng càng điểm cao ⚖️". Tiêu đề này không lặp khuôn "Thị trấn nơi…" hay "Thế giới…" của các video trước.
- Tag không có từ hướng trẻ em.
- mp4 720×1280, 30 fps, h264 + aac, **48,8 s**, phụ đề burn-in. Đã xem 2 khung hình.

### Phát hiện
- `scripttext` ước tính 40,7 s, nhưng giọng VieNeu thật dài 49,5 s, tức chậm hơn ước tính khoảng 20%. Độ dài vẫn nằm trong khoảng cho phép (≤ 1,3×), nhưng nếu muốn sát 40 s thì cần chỉnh hệ số tốc độ đọc trong `scripttext.py` (khoảng ×1,2).

### Chưa làm
- Chưa đăng YouTube. Chỉ đăng khi người dùng đồng ý.
- Chưa mở PR.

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
