# Báo cáo Phase 1 — độ tin cậy dữ liệu

> Ngày: 2026-12-01–02 · Trạng thái: đã kiểm tra phạm vi 480 trang; 283 sitemap rỗng vẫn được crawler giữ trạng thái cần xem lại.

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

## Kết quả backfill ngày 02/12

- Đã kiểm tra đủ trang 1–480: **197 trang có URL**, **283 trang trả XML `urlset` hợp lệ nhưng không có `loc`**. Toàn bộ 283 trang rỗng được gọi lại và phân tích XML riêng: 283 rỗng, 0 phản hồi sai XML, 0 lỗi kết nối. Một trang rỗng có thể nằm giữa các trang có dữ liệu (ví dụ 199 rỗng, 198 và 200 có URL); không suy diễn cả đoạn theo trang đầu tiên rỗng.
- Theo code hiện tại, sitemap rỗng được giữ trong `failed_pages`, không tự đánh dấu hoàn tất. Đây là giới hạn vận hành còn lại: cần xem lại nếu nguồn thay đổi; không khẳng định 480 trang đều có dữ liệu.
- Lượt backfill bị gián đoạn do `RequestTimeTooSkewed` sau khi máy ngủ. Clock guard của lịch 7:00 đã chờ đồng bộ; URL lỗi của trang 124 đã được thử lại thành công.
- Lượt 7:00 ngày 02/12: 40 trang thành công, 0 trang lỗi; loader thêm 5 và cập nhật 37 lượt; `dbt build` PASS=22. Job kết thúc 08:49:31 sau khi máy/đồng hồ đồng bộ.
- Load tiếp partition 02/12: 71 file, 42 dòng, 5 mới, 37 cập nhật ở lượt hằng ngày; lượt sau đọc thêm các object, 7 mới và 70 cập nhật. Vì có trùng giữa trang, số dòng load không bằng số job phân biệt.

```text
load.partition dt=2026-12-02 files=143 rows=77 inserted=7 updated=70
SQL: postings=104 unique_ids=104 first_seen_dt_not_null=104
MinIO vs DB: unique_ids=104 missing=0 first_seen_dt_mismatch=0
stg_job_skills: rows=337 distinct_skills=139
dbt build: PASS=22 WARN=0 ERROR=0
dbt source freshness: PASS
```

Theo ngày đầu: 2026-11-26: 61; 2026-11-30: 16; 2026-12-01: 15; 2026-12-02: 12. Đây là ngày hệ thống ghi nhận theo partition, không phải ngày đăng tuyển.

## Việc còn theo dõi

- 283 sitemap rỗng vẫn hiện trong danh sách trang lỗi của partition 02/12; các sitemap này đã được kiểm tra XML rỗng lần hai. Crawler chưa phân loại riêng sitemap rỗng hợp lệ.
- Daily script chỉ chạy ngày hiện tại; retry partition cũ phải chỉ rõ `--date`. Freshness chưa nối vào lịch hằng ngày.
- Chưa xây dimensions/facts/marts.


## Kết quả tạm thời ngày 01/12

```text
load.partition dt=2026-12-01 files=94 rows=65 inserted=15 updated=50
SQL: postings=92, with_first_seen=92, unique_ids=92
dbt: PASS=22 WARN=0 ERROR=0
```

Lượt crawl dừng có chủ đích sau trang 94 trước nửa đêm. Trang 95 chưa hoàn tất và sẽ được crawl lại. Các trang 1–40 đã được kiểm tra lại bằng code mới.
