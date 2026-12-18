# Đăng video robo lên YouTube

Tab **Đăng** → mục **4. Đăng lên YouTube**: gửi `<project>.mp4` kèm tiêu đề, mô tả, tag (mục 1) và thumbnail (mục 3) lên kênh
đã kết nối. Mặc định để riêng tư; chọn **Hẹn giờ công khai** thì gửi `privacyStatus=private` + `publishAt`.

## Cài trong Google Cloud (làm một lần)

1. **Project**: vào <https://console.cloud.google.com>, tạo project mới (ví dụ `robo-youtube`).
2. **Bật API**: *APIs & Services → Library* → tìm **YouTube Data API v3** → *Enable*.
3. **Màn hình xin quyền** (*Google Auth Platform*):
   - *Branding*: tên app, email hỗ trợ, email liên hệ, trang chủ `https://video.cloudstudio.fyi`, quyền riêng tư
     `https://video.cloudstudio.fyi/privacy.html`, authorized domain `cloudstudio.fyi` (thiếu thì nút Publish app bị mờ).
   - *Audience*: **External**.
   - *Data Access*: thêm hai scope
     - `https://www.googleapis.com/auth/youtube.upload` (tải video, đặt thumbnail)
     - `https://www.googleapis.com/auth/youtube.readonly` (đọc tên kênh, trạng thái xử lý video)
   - *Audience → Publishing status*: bấm **Publish app** để sang **In production**. Nếu để *Testing*, refresh token chỉ sống
     **7 ngày** và phải thêm tài khoản vào *Test users*.
   - Không cần gửi Google xác minh khi chỉ mình dùng: lúc kết nối sẽ có màn hình "Google chưa xác minh ứng dụng này" →
     *Nâng cao → Đi tới …*.
4. **OAuth client**: *Clients → Create client* → loại **Web application** → *Authorized redirect URIs* thêm đúng từng ký tự:

   ```
   https://video.cloudstudio.fyi/api/robo/youtube/callback
   ```

   Không cần điền *Authorized JavaScript origins*. Chép lại **Client ID** và **Client secret**.
5. **Điền vào `.env`** ở gốc repo trên máy chạy app (file này đã nằm trong `.gitignore`):

   ```
   YOUTUBE_CLIENT_ID=...
   YOUTUBE_CLIENT_SECRET=...
   ```

   rồi nạp lại container: `docker compose up -d app` (không chạy khi đang có video render dở trong app).
6. **Kết nối kênh**: mở <https://video.cloudstudio.fyi>, vào tab Đăng của một project, bấm **Kết nối YouTube**, chọn tài khoản và
   đúng kênh, tick đủ cả hai quyền.

Trên kênh: xác minh số điện thoại tại <https://www.youtube.com/verify> thì mới đặt được thumbnail riêng.

## Cần biết

- Refresh token lưu ở `output/youtube/token.json` trên server (ngoài git). Ai đọc được thư mục `output/` thì dùng được token này.
  "Ngắt kết nối" xoá file và thu hồi quyền ở Google.
- Trang đang nằm sau Cloudflare Access, callback OAuth đi qua trình duyệt đã đăng nhập Access nên không cần mở ngoại lệ.
- Thumbnail được đặt **sau khi** YouTube xử lý xong video (yêu cầu của API với Shorts), nên lượt đăng còn chạy vài phút sau khi gửi xong file.
- App khởi động lại giữa chừng thì tự gửi tiếp đúng phiên cũ, không tạo video trùng. Đăng lại một project đã đăng thì phải xác nhận.
- Hạn mức mặc định: 100 lượt upload mỗi ngày cho một project Google Cloud (tài liệu của Google, 12/2026).
- Bình luận ghim và playlist vẫn phải làm tay trong YouTube Studio.
- Test (Google giả lập, không gọi mạng): `.venv\Scripts\python.exe tests\test_youtube.py`.
