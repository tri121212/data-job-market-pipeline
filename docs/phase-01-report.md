# Báo cáo Phase 1 — độ tin cậy dữ liệu

> Ngày: 2026-12-01 · Trạng thái: **đang thực hiện**, backfill chưa kết thúc.

## Mục tiêu và thay đổi

- `first_seen_dt` giữ ngày partition sớm nhất đã thấy; `dt` tiếp tục ghi partition được load gần nhất.
- Loader tự migration bảng hiện có; dbt staging hiển thị cột mới và kiểm tra không null.
- Crawler lưu các URL lỗi, chỉ đánh dấu trang xong khi không còn URL lỗi và giữ kết quả đã thu thập khi thử lại. Retry partition cũ cần chỉ rõ `--date`.
- Kiểm thử loader với PostgreSQL trong database tạm; CI có chạy test này. Bỏ dependency `structlog` không dùng.
- Backfill đã kiểm tra xong trang 1–94 ngày 01/12; tiếp tục từ trang 95 ngày 02/12 để ngày partition phản ánh ngày thu thập.

## Bằng chứng trước backfill

- MinIO có 285 file job, chứa 77 ID phân biệt; PostgreSQL có 77 dòng. Cả 77 ID đều có trong object.
- Ngày partition sớm nhất khớp ngày `first_seen_at` theo múi giờ Việt Nam cho 77/77 dòng. Sau migration: 77 dòng có `first_seen_dt`, 32 dòng có `dt` khác ngày đầu.
- `TEST_POSTGRES_DSN=... make test`: 70 test qua, bao gồm test PostgreSQL cô lập. `make lint`: All checks passed. `make dbt-build`: PASS=22 WARN=0 ERROR=0.

## Còn lại

Chờ backfill và retry các URL lỗi, load partition qua `ingestion/load.py`, chạy dbt và kiểm tra SQL. Ghi kết quả thực tế và hạn chế ở đây sau khi hoàn tất.

## Kết quả tạm thời ngày 01/12

```text
load.partition dt=2026-12-01 files=94 rows=65 inserted=15 updated=50
SQL: postings=92, with_first_seen=92, unique_ids=92
dbt: PASS=22 WARN=0 ERROR=0
```

Lượt crawl dừng có chủ đích sau trang 94 trước nửa đêm. Trang 95 chưa hoàn tất và sẽ được crawl lại. Các trang 1–40 đã được kiểm tra lại bằng code mới.
