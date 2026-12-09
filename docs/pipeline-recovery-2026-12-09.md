# Báo cáo kiểm tra và chạy lại pipeline — 09/12/2026

## Lượt 7 giờ

- Bắt đầu 07:08:17, `run_id=20261209T000817Z-98561`, launchd exit 1.
- Docker VM ban đầu lệch 1.928 giây. Script báo sau đó lệch 1 giây, nhưng MinIO vẫn trả `RequestTimeTooSkewed` khi ghi trạng thái crawl và khi liệt kê object để load. Không đủ dữ liệu để kết luận vì sao sau phép đo vẫn lỗi.
- Bước load thất bại; freshness, dbt và kiểm tra chất lượng không chạy. Log ghi `alert.sent`, chưa xác nhận thư đã đến hộp thư.

## Lượt chạy lại

- Theo yêu cầu chủ dự án, chạy `bash scripts/daily_pipeline.sh` lúc 13:51:41, `run_id=20261209T065141Z-10914`. Đồng hồ khi bắt đầu báo lệch 0 giây; crawler ghi được trạng thái vào MinIO.
- Trang sitemap 1, 2 và 3 đều thất bại sau retry, log ghi `SSLError`; mỗi trang ghi `seen=0`. Kiểm tra độc lập `curl -I --max-time 15` tới sitemap trang 1 trả timeout (mã 28), trong khi HTTPS tới example.com trả HTTP 200. Kết quả chỉ cho thấy kết nối TopDev từ môi trường này đang lỗi, chưa xác định nguyên nhân phía nguồn hay đường mạng.
- Dừng nhóm tiến trình lượt chạy lại bằng SIGTERM sau ba trang thất bại liên tiếp, mã 143, để tránh tiếp tục thử lặp hết 40 trang. Crawler đã ghi trạng thái thất bại từng trang qua code hiện có; không sửa state bằng tay. Lượt này chưa đến bước load, freshness, dbt hay quality; không thể coi là khôi phục thành công.
- Đối chiếu PostgreSQL sau đó: `raw_jobs=119`, `first_seen_today=0`, `fact_jobs=119`, `latest_seen_vn=2026-12-08 09:34:51.994345`. Không chứng minh hôm nay không có tin mới trên nguồn; crawl chưa hoàn tất.

## Kiểm tra bộ bảo vệ đồng hồ

- Code cũ coi phép đo thất bại là `0`, có thể báo sai đã đồng bộ. Đã thay bằng dừng có lỗi khi không đọc được giờ, và thêm phép đọc MinIO có ký trước khi crawl. Thử phép đọc trên MinIO thật: `storage.preflight=PASS`.
- Test cô lập kiểm tra số lệch, lỗi đọc giờ, dữ liệu giờ sai/thiếu, và phản ứng với thành công/thất bại của phép đọc MinIO. Cơ chế mới kiểm tra thời điểm bắt đầu, không đảm bảo đồng hồ không lệch trở lại trong lúc crawl; chưa chứng minh xử lý được nguyên nhân cụ thể của lỗi 7 giờ.
- Sau khi kết nối TopDev hoạt động trở lại, chạy lại theo runbook và xác nhận `scrape.done`, `load.done`, freshness, dbt và quality cùng số liệu PostgreSQL. Chưa chạy lại tới thành công trong báo cáo này.

## Kiểm thử thay đổi

Đã chạy `make test && make lint && make dbt-build` sau khi dừng lượt crawl: pytest thành công (3 test PostgreSQL cô lập bỏ qua do không cấu hình DSN), lint `All checks passed!`, dbt `PASS=69 WARN=0 ERROR=0`. Đây là dbt build thủ công trên dữ liệu hiện có, không phải bằng chứng lượt crawl ngày 09/12 đã hoàn thành.
