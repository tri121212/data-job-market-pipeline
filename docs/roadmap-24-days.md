# Lộ trình 24 ngày — Data Engineer Portfolio (fresher)

**Mục tiêu đầu ra:** 1 flagship project end-to-end (ELT thị trường IT Việt Nam) + 1 streaming project + CI xanh + README/demo → đủ sức qua vòng CV và trả lời phỏng vấn fresher.

**Thể thức:** 2h/ngày, 6 ngày/tuần, 1 ngày buffer. Chia mỗi ngày: 20' đọc lý thuyết → 80' code → 20' viết README + commit.

**Nguyên tắc:** mỗi ngày phải kết thúc bằng một commit chạy được. Không code thêm tính năng khi pipeline chưa xanh.

**Chi phí:** toàn bộ chạy local bằng Docker → $0 API. Chỉ tốn token khi nhờ AI debug; giữ context nhỏ (grep theo file, đừng đọc cả repo).

---

## Chuẩn bị trước Ngày 1 (30–60 phút)

- [ ] Docker Desktop chạy được: `docker run --rm hello-world`
- [ ] Python **3.12** (đừng dùng 3.14 — dbt/airflow chưa hỗ trợ ổn định), dùng `pyenv` hoặc `uv python install 3.12`
- [ ] git đã cấu hình `user.name` / `user.email`
- [ ] Editor: VS Code + extension Python, SQLTools, Docker
- [ ] Tài khoản GitHub + repo public tên `data-job-market-pipeline`
- [ ] Cài `make`, `direnv` (tuỳ chọn)

Dự án gồm 2 repo (hoặc 1 repo nhiều thư mục):
1. `data-job-market-pipeline` — flagship
2. `crypto-streaming-pipeline` — project phụ

---

## TUẦN 1 — Ingestion & hạ tầng

### Ngày 1 — Dựng khung repo + hạ tầng chạy được
**Mục tiêu:** `make up` bật được Postgres + MinIO; repo có cấu trúc chuẩn.
**Việc:**
- Tạo cấu trúc: `ingestion/`, `dags/`, `dbt/`, `quality/`, `docker/`, `.github/workflows/`, `docs/`
- `docker-compose.yml`: postgres:16, minio, (để Airflow tuần 3)
- `.env.example`, `.gitignore`, `requirements.txt` (pin version), `Makefile` (`up`, `down`, `logs`, `test`)
- `pre-commit` với ruff + black
**Xong khi:** `make up` → `psql` connect được, MinIO console mở ở `localhost:9001`, `git commit` đầu tiên.

### Ngày 2 — Khảo sát nguồn dữ liệu
**Mục tiêu:** hiểu chính xác cấu trúc dữ liệu trước khi code.
**Việc:**
- Đọc `robots.txt` của ITviec/TopCV, ghi chú giới hạn
- Lưu 3 trang mẫu (HTML) vào `docs/samples/`
- Viết `ingestion/explore.py`: fetch 1 trang, parse ra list job với các field: `title`, `company`, `salary_raw`, `location`, `level`, `skills`, `posted_at`, `url`
- Ghi lại selector + edge case vào `docs/source-notes.md`
**Xong khi:** in ra được ≥5 job đúng field, ghi chú rõ trang nào JS-rendered (nếu có → cần Playwright).

### Ngày 3 — Scraper v1 (có lịch sự)
**Mục tiêu:** lấy được 1 ngày dữ liệu raw vào MinIO.
**Việc:**
- `requests` + `BeautifulSoup` (hoặc `playwright` nếu JS)
- Rate limit (1 req/2s), `User-Agent` rõ ràng, retry với backoff, timeout
- Pagination đến hết; dừng khi gặp trang trùng
- Ghi raw: `s3://raw/jobs/dt=YYYY-MM-DD/page=NNN.json`
**Xong khi:** chạy 1 lần ra ≥300 job, raw file nằm trong MinIO, chạy lại không ghi trùng (idempotent theo `page` + `dt`).

### Ngày 4 — Load raw vào Postgres (idempotent)
**Mục tiêu:** raw landing table, chạy lại không duplicate.
**Việc:**
- Bảng `raw.job_postings (id text pk, payload jsonb, source_url, ingested_at, dt date)`
- `id = sha256(url)`; load bằng `INSERT ... ON CONFLICT (id) DO UPDATE`
- Loader đọc từ MinIO, log số insert/update/skip
**Xong khi:** chạy loader 2 lần liên tiếp → lần 2 báo `0 inserted`, count không đổi.

### Ngày 5 — Chuẩn hoá field + unit test
**Mục tiêu:** biến raw thành field dùng được, có test.
**Việc:**
- Parser salary: "20–30 triệu", "1000 USD", "Thoả thuận" → `salary_min`, `salary_max`, `currency`, `is_negotiable`
- Normalize skill: "js"→"JavaScript", "postgres"→"PostgreSQL"; tách `job_skills`
- `pytest` cho 10 case salary + 5 case skill (dùng dữ liệu thật đã lưu)
**Xong khi:** `pytest` xanh, coverage phần parser >80%.

### Ngày 6 — Dọn dẹp + logging
**Mục tiêu:** code đủ sạch để người khác đọc.
**Việc:**
- Logging JSON có `run_id`, `dt`, `rows`
- Config qua env (`pydantic-settings`), không hard-code
- README mục 1: bài toán, kiến trúc (Mermaid), cách chạy
**Xong khi:** người lạ clone repo, đọc README, chạy `make up && make ingest` thành công.

---

## TUẦN 2 — Modeling với dbt

### Ngày 7 — dbt init + model đầu tiên
**Mục tiêu:** dbt kết nối Postgres, có `stg_job_postings`.
**Việc:**
- Cài `dbt-postgres` (trong venv 3.12 hoặc container), `dbt init`, cấu hình `profiles.yml`
- `models/staging/stg_job_postings.sql`: parse JSONB → cột, dedupe theo `id`, lấy bản mới nhất
- `dbt run` + `dbt test` cơ bản (not_null, unique)
**Xong khi:** `dbt run` tạo view `stg_job_postings` đúng số dòng.

### Ngày 8 — Staging hoàn chỉnh
**Mục tiêu:** chuẩn hoá sâu.
**Việc:**
- `stg_job_skills` (unnest mảng skill), map skill alias
- Chuẩn hoá `location` (Hà Nội/HCM/Remote), `level` (Intern/Fresher/Junior/Mid/Senior)
- Data test: `unique_combination_of_columns`, `accepted_values` cho level/currency
**Xong khi:** `dbt build` xanh, không còn null bất thường ở field chính.

### Ngày 9 — Dimensions
**Mục tiêu:** star schema bắt đầu hình thành.
**Việc:**
- `dim_company` (surrogate key bằng `dbt_utils.generate_surrogate_key`), `dim_skill`, `dim_location`, `dim_date`
- `dbt_utils` package trong `packages.yml`
- Test `relationships` giữa fact và dim
**Xong khi:** 4 dim tables có test uniqueness trên key.

### Ngày 10 — Facts
**Mục tiêu:** grain rõ ràng, test chặt.
**Việc:**
- `fct_job_postings` (grain: 1 posting), gắn FK tới dim, thêm `is_active`, `salary_mid`
- `fct_job_skills` (grain: posting × skill)
- Test: uniqueness trên grain, not_null FK, relationships
**Xong khi:** `dbt build` xanh; vẽ được ERD trong `docs/`.

### Ngày 11 — Marts phân tích
**Mục tiêu:** bảng trả lời câu hỏi kinh doanh.
**Việc:**
- `mart_skill_demand` (số job theo skill, so sánh 7 ngày vs 30 ngày)
- `mart_salary_by_skill` (median/min/max, chỉ job có lương)
- `mart_top_companies` (số job, skill đa dạng)
- Ít nhất 1 model **incremental** (`materialized='incremental'`, `unique_key`, `is_incremental()` filter)
**Xong khi:** query tay ra insight thật, ghi 3 insight vào README.

### Ngày 12 — Docs + lineage
**Mục tiêu:** dbt docs như một sản phẩm.
**Việc:**
- Viết `schema.yml` description cho mọi model/cột quan trọng
- `dbt docs generate && dbt docs serve` → chụp ảnh lineage
- Thêm `exposures` cho dashboard
**Xong khi:** ảnh lineage trong README, `dbt build` xanh toàn bộ.

---

## TUẦN 3 — Orchestration, dashboard, data quality

### Ngày 13 — Airflow chạy DAG đầu tiên
**Mục tiêu:** 3 task nối nhau: ingest → load → dbt run.
**Việc:**
- Thêm Airflow vào `docker-compose.yml` (image `apache/airflow:2.9.x`, LocalExecutor, postgres metadata riêng)
- DAG `daily_job_market`: `PythonOperator`/`BashOperator` → `dbt run` + `dbt test`
- Chạy trigger 1 lần, xem log từng task
**Xong khi:** DAG xanh end-to-end trên UI Airflow.

### Ngày 14 — Incremental & backfill
**Mục tiêu:** tôn trọng `execution_date`.
**Việc:**
- Dùng `{{ ds }}` làm `dt`, không dùng `datetime.now()`
- Bật `catchup=True`, backfill 7 ngày (lưu ý rate limit scraper → `max_active_runs=1`)
- Test retry: kill task giữa chừng, chạy lại không duplicate
**Xong khi:** backfill 7 ngày ra đúng số ngày partition, không trùng.

### Ngày 15 — Schedule, retry, alert
**Mục tiêu:** pipeline tự chạy và tự báo lỗi.
**Việc:**
- Schedule `0 23 * * *` (giờ VN), `retries=3`, `retry_delay`
- `on_failure_callback` gửi Telegram/Slack webhook
- `sla` + email/notification khi trễ
**Xong khi:** cố tình làm fail 1 task → nhận được tin nhắn cảnh báo.

### Ngày 16 — Dashboard Metabase
**Mục tiêu:** 3 biểu đồ kể chuyện.
**Việc:**
- Metabase trong compose, connect Postgres (read-only user cho marts)
- Dashboard: xu hướng nhu cầu skill, lương theo skill, top công ty
- Lưu ảnh PNG vào `docs/screenshots/`
**Xong khi:** dashboard mở bằng 1 lệnh, ảnh nằm trong README.

### Ngày 17 — Data quality & freshness
**Mục tiêu:** chứng minh "production mindset".
**Việc:**
- Great Expectations (hoặc dbt tests nâng cao): row count trong khoảng, không giảm >30% so với hôm trước, freshness < 24h
- Test cố tình inject dữ liệu xấu → pipeline fail đúng chỗ
**Xong khi:** có alert thật khi dữ liệu lỗi; ghi lại case study đó.

### Ngày 18 — Buffer + README hoàn chỉnh
**Mục tiêu:** repo "bán được".
**Việc:**
- README: bài toán, kiến trúc, tech stack, cách chạy, kết quả/insight, hạn chế, hướng phát triển
- `make demo` chạy toàn bộ từ đầu
- Dọn TODO, xoá file rác
**Xong khi:** một người ngoài chạy được trong ≤10 phút.

---

## TUẦN 4 — Streaming + portfolio hóa

### Ngày 19 — Kafka + producer
**Mục tiêu:** dữ liệu realtime chảy vào Kafka.
**Việc:**
- Kafka KRaft (1 broker) trong compose, topic `crypto.trades`
- Producer đọc Binance WebSocket (`btcusdt@trade`), ghi JSON vào topic
- Consumer CLI in ra để kiểm tra
**Xong khi:** thấy message chảy liên tục, có key + timestamp.

### Ngày 20 — Spark Structured Streaming
**Mục tiêu:** aggregate theo cửa sổ.
**Việc:**
- `spark-submit` job: read Kafka → parse schema → `withWatermark("event_time", "2 minutes")` → window 1 phút → OHLC → Parquet partition `dt/hour`
- Checkpoint ra MinIO/S3
**Xong khi:** Parquet sinh ra liên tục, query lại thấy nến 1 phút.

### Ngày 21 — Exactly-once & late data
**Mục tiêu:** xử lý đúng dữ liệu trễ/trùng.
**Việc:**
- Checkpoint + `foreachBatch` idempotent (merge theo `window_start, symbol`)
- Test: bơm event trễ 5 phút → vẫn vào đúng cửa sổ; replay → không nhân đôi
- Ghi lại cách verify vào README
**Xong khi:** chạy lại job không duplicate output.

### Ngày 22 — Dashboard streaming
**Mục tiêu:** nhìn thấy kết quả.
**Việc:**
- Streamlit đọc Parquet (DuckDB) hoặc Metabase
- Biểu đồ nến 1 phút + volume, tự refresh
**Xong khi:** demo chạy được, chụp GIF ngắn.

### Ngày 23 — CI GitHub Actions
**Mục tiêu:** badge xanh trên repo.
**Việc:**
- Workflow: `ruff`, `pytest`, `dbt build --target ci` với service container Postgres
- Cache pip, chạy <5 phút
- Badge + hướng dẫn trong README
**Xong khi:** PR giả lập xanh, badge hiển thị.

### Ngày 24 — Đóng gói portfolio
**Mục tiêu:** sẵn sàng gửi CV.
**Việc:**
- README tổng 2 project + sơ đồ Mermaid
- Video demo 3 phút (quay màn hình: chạy `make demo`, xem Airflow, dashboard)
- Chuẩn bị câu trả lời 5 câu phỏng vấn (xem dưới)
- Viết 3 bullet CV kèm số liệu: "pipeline 500 job/ngày, 8 dbt model, 30 test, chạy <3 phút"
**Xong khi:** gửi link repo cho 1 người bạn, họ hiểu trong 5 phút.

---

## 5 câu phỏng vấn phải trả lời được

1. **Incremental thế nào để không miss/duplicate?** → watermark theo `dt`, `unique_key` + merge, idempotent theo hash URL; backfill bằng `execution_date`.
2. **Dữ liệu đến trễ?** → late-arriving partition, reprocess theo `dt`, không dùng `now()`.
3. **Backfill 3 tháng?** → DAG `catchup`, partition theo ngày, `max_active_runs=1` để không bị rate limit.
4. **Schema thay đổi?** → schema contract test, staging chịu được field mới, alert khi cột biến mất.
5. **Chi phí/hiệu năng?** → partition + cluster, incremental thay full refresh, đo thời gian từng task.

---

## Bản rút gọn 14 ngày (nếu bận)
- Ngày 1–4: ingestion + load (bỏ MinIO, ghi Parquet local cũng được)
- Ngày 5–8: dbt staging + star schema + 1 mart
- Ngày 9–11: Airflow DAG + incremental
- Ngày 12–13: Metabase + tests
- Ngày 14: README + demo video
→ Bỏ streaming; vẫn đủ 1 project end-to-end.

## Dấu hiệu bạn đang đi sai
- Ngày 5 mà pipeline chưa chạy end-to-end → cắt bớt field, làm thô trước.
- Đang viết dashboard khi chưa có test → dừng, quay lại test.
- Đang học Spark khi chưa làm xong dbt → streaming là project 2, không phải ngày 3.
- README chỉ có "cách chạy" mà không có "tại sao thiết kế vậy" → viết lại.
