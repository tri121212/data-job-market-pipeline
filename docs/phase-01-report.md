# Báo cáo Phase 1 — độ tin cậy dữ liệu

> Ngày: 2026-12-01 · Trạng thái: **đang thực hiện**, backfill chưa kết thúc.

## Mục tiêu và thay đổi

- `first_seen_dt` giữ ngày partition sớm nhất đã thấy; `dt` tiếp tục ghi partition được load gần nhất.
- Loader tự migration bảng hiện có; dbt staging hiển thị cột mới và kiểm tra không null.
- Crawler lưu các URL lỗi, chỉ đánh dấu trang xong khi không còn URL lỗi và giữ kết quả đã thu thập khi thử lại. Retry partition cũ cần chỉ rõ `--date`.
- Kiểm thử loader với PostgreSQL trong database tạm; CI có chạy test này. Bỏ dependency `structlog` không dùng.
- Backfill 480 trang đã bắt đầu, bao gồm kiểm tra lại trang từng được đánh dấu xong bởi phiên bản cũ.

## Bằng chứng trước backfill

- MinIO có 285 file job, chứa 77 ID phân biệt; PostgreSQL có 77 dòng. Cả 77 ID đều có trong object.
- Ngày partition sớm nhất khớp ngày `first_seen_at` theo múi giờ Việt Nam cho 77/77 dòng. Sau migration: 77 dòng có `first_seen_dt`, 32 dòng có `dt` khác ngày đầu.
- `TEST_POSTGRES_DSN=... make test`: 70 test qua, bao gồm test PostgreSQL cô lập. `make lint`: All checks passed. `make dbt-build`: PASS=22 WARN=0 ERROR=0.

## Còn lại

Chờ backfill và retry các URL lỗi, load partition qua `ingestion/load.py`, chạy dbt và kiểm tra SQL. Ghi kết quả thực tế và hạn chế ở đây sau khi hoàn tất.
