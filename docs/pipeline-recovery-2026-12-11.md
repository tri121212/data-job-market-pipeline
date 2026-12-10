# Báo cáo kiểm tra nguồn và xử lý lỗi crawl — 11/12/2026

## Hiện trạng

Lúc kiểm tra khoảng 01:13 ngày 11/12 giờ Việt Nam, lịch 7:00 cùng ngày chưa đến. Lượt gần nhất ngày 10/12 bắt đầu 07:00:04, cả 40 sitemap đều lỗi HTTPS sau retry; `pages_ok=0`, `pages_failed=40`, `jobs_seen=0`, `rows=0`. Kiểm tra chất lượng báo dữ liệu quá 24 giờ; log ghi `alert.sent`, không xác nhận thư đã được nhận.

Lúc kiểm tra ngày 11/12, `curl` xác thực chứng chỉ và nhận HTTP 200; hàm `fetch` của crawler đọc được sitemap (`sitemap_fetch=PASS bytes=6986`). Điều này chứng minh kết nối hoạt động tại thời điểm kiểm tra, chưa xác định nguyên nhân sâu của lỗi HTTPS ngày 10/12 hoặc đảm bảo nguồn tiếp tục hoạt động.

PostgreSQL khi kiểm tra: `raw_jobs=119`, `fact_jobs=119`, `latest_seen_vn=2026-12-08 09:34:51.994345`, `first_seen_today=0`. Không thể kết luận nguồn không có tin mới vì chưa crawl thành công. Docker Desktop đã được khởi động cho môi trường; lịch launchd vẫn đặt 7:00.

## Thay đổi và kiểm thử

Crawler dừng sau ba sitemap liên tiếp gặp lỗi kết nối hoặc timeout sau retry. Nó lưu trạng thái từng trang đã thử, ghi số trang chưa thử và trả mã lỗi; những trang chưa thử vẫn được xét khi chạy lại. Một sitemap truy cập được hoặc một loại lỗi khác đặt lại bộ đếm; lỗi trang job riêng không kích hoạt ngưỡng này. Các lỗi HTTP và dữ liệu sitemap sai vẫn được xử lý như trước.

Kiểm thử cô lập bao gồm ba lỗi rồi dừng, chạy lại tiếp tục cả năm trang, kết nối phục hồi giữa chừng, và lỗi kết nối được bọc trong `RetryError`. Cơ chế này giảm số lần thử khi có sự cố nguồn; không tự sửa mạng, không đảm bảo nguồn sẵn sàng lúc 7:00, và có thể dừng sớm nếu ba trang liên tiếp lỗi kết nối cục bộ.

Không chạy crawler ngày 11/12 lúc 01h vì nó sẽ đánh dấu trang đã hoàn thành cho cùng ngày và có thể khiến lượt 7h bỏ qua các trang đó. Cần kiểm tra log và PostgreSQL sau lịch 7:00 để xác nhận kết quả thực tế.

Kết quả kiểm tra trước commit: `make test` thành công (3 test PostgreSQL cô lập bỏ qua vì chưa cấu hình DSN), `make lint` báo `All checks passed!`, dbt build thủ công báo `PASS=69 WARN=0 ERROR=0`, kiểm tra định dạng báo `75 files already formatted`. Đây là kiểm thử trên dữ liệu hiện có, không phải kết quả crawl 7h.
