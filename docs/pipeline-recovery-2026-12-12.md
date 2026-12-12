# Báo cáo xử lý pipeline ngày 12/12/2026

## Lượt tự động 7h

Lượt `20261212T000842Z-69982` bắt đầu 07:08:42 và thất bại. Sau khi chờ đồng bộ, script đo lệch 255 giây và phép đọc thử MinIO thành công; sau đó các yêu cầu GET và LIST bị MinIO từ chối với `RequestTimeTooSkewed`. Loader thất bại, chưa chạy dbt hoặc quality. Log không đủ để xác định nguyên nhân cụ thể sau phép thử thành công.

Thông báo email cũng thất bại tại bước phân giải tên máy chủ SMTP (`socket.gaierror`). Lúc kiểm tra lại, DNS `smtp.gmail.com` phân giải được và kết nối SMTP STARTTLS thành công, chưa gửi thư thử hay xác minh đăng nhập và nhận thư.

## Lượt chạy lại

Theo yêu cầu chủ dự án, chạy `bash scripts/daily_pipeline.sh`, `run_id=20261212T033947Z-98331`. Trước đó đồng hồ host/container trùng nhau, đọc MinIO có ký và lấy sitemap TopDev thành công. Kết thúc 10:49:20, exit 0:

```text
scrape.done pages_ok=40 pages_failed=0 jobs_seen=800 jobs_it=32
load.done rows=32 inserted=7 updated=25
freshness PASS
dbt PASS=69 WARN=0 ERROR=0
quality.passed
```

Đối chiếu PostgreSQL: trước chạy lại 119 tin; sau chạy `raw_jobs=126`, `first_seen_today=7`, `fact_jobs=126`, `job_skill_rows=392`, `latest_seen_vn=2026-12-12 10:49:13.486174`. So sánh số dòng với hôm trước bị bỏ qua vì không có baseline thành công. Không thể tái tạo snapshot các ngày thất bại từ crawl hiện tại.

## Thay đổi và giới hạn

Đo thời gian host trước và sau lệnh Docker; nếu phép đo kéo dài quá 5 giây, đồng hồ host đi lùi hoặc kết quả không hợp lệ, phép đo trả lỗi thay vì dùng timestamp cũ. Khoảng lệch được tính bảo thủ theo hai đầu khoảng đo. Đây là một khả năng khiến phép đo cũ đánh giá sai khi tiến trình bị dừng/chậm; chưa chứng minh đó là nguyên nhân của lượt 7h và không bảo đảm đồng hồ không lệch sau phép đo.

Cảnh báo SMTP thử kết nối lại tối đa ba lần, chờ 5 và 10 giây khi lỗi kết nối/DNS. Không retry sau khi bắt đầu gửi email vì không biết máy chủ đã nhận hay chưa. Test cô lập mô phỏng DNS lỗi tạm thời, lỗi kéo dài, gửi lỗi và phép đo Docker bị chậm; không gửi email thật. Lượt chạy lại dùng phiên bản code trước thay đổi và không chứng minh lịch tự động ngày tiếp theo thành công.

Kiểm tra trước commit: `make test` thành công (3 test PostgreSQL cô lập bỏ qua vì chưa cấu hình DSN), `make lint` báo `All checks passed!`, `make dbt-build` báo `PASS=69 WARN=0 ERROR=0`, `ruff format --check` báo `76 files already formatted`.
