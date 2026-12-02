# Báo cáo ngày 13 — Airflow

Ngày 02/12/2026: thêm profile Docker Compose riêng cho Airflow 2.9.3, PostgreSQL metadata riêng và DAG `job_market_pipeline`. Ba task theo thứ tự: crawl một trang TopDev → load bằng `ingestion.load` → dbt deps, freshness và build. Môi trường Python của pipeline được tách khỏi môi trường Airflow để tránh xung đột dependency.

DAG không có lịch tự động; launchd vẫn chạy 7:00. Không kích hoạt DAG gần hoặc trong lúc launchd chạy: hiện chưa có khóa dùng chung giữa hai bộ điều phối. Ngày 14 mới xử lý ngày chạy và backfill; ngày 15 mới xử lý lịch và cảnh báo.

## Kiểm chứng hiện có

- `make up`: chỉ thấy `djm-postgres` và `djm-minio`, cả hai healthy.
- `make test && make lint && make dbt-build`: thành công sau khi thêm test DAG; pytest 75 đạt, 1 bỏ qua vì chưa cấu hình DSN; dbt `PASS=69 WARN=0 ERROR=0 SKIP=0`.
- `pytest -q tests/test_airflow_dag.py`: `1 passed`; kiểm tra DAG thủ công và thứ tự task.
- PostgreSQL: `raw.job_postings` 104 dòng / 104 source_id phân biệt; `fct_job_skills` 337 dòng.
- Airflow: DAG `manual__2026-12-02T14:19:03+00:00` thành công; ba task `scrape`, `load`, `dbt` đều `success`. Đã đăng nhập và nhận HTTP 200 từ trang grid của DAG.
- `scrape`: `to_crawl=0`, `scrape.nothing_to_do` vì trang 1 đã được xử lý trong partition ngày 02/12; lần kiểm tra này chưa chứng minh crawl HTTP mới.
- `load`: `rows=77, inserted=0, updated=77`; sau chạy DB vẫn 104 posting / 104 ID duy nhất và 337 job–skill.
- Task `dbt`: `PASS=69 WARN=0 ERROR=0 SKIP=0`.
- Lần build đầu lỗi quyền đọc requirements; Dockerfile tạo thư mục và cấp quyền đọc trong image để khắc phục.

## Cách chạy

Chạy `make airflow-up`, mở `http://localhost:8080`. File `.env.airflow` được sinh một lần tại máy và chứa tài khoản, mật khẩu UI; không commit hoặc chia sẻ file này. Sau đó bật DAG và chạy thủ công ngoài giờ launchd. Dùng `make airflow-down` để dừng Airflow mà vẫn giữ metadata và stack dữ liệu.
