# Hồ sơ bàn giao — Data Job Market Pipeline

> Cập nhật: **2026-12-01** · Trạng thái: 9/24 ngày (xem [../STATUS.md](../STATUS.md))
> Mục đích: một người (hoặc agent) đọc file này trong 15 phút là tiếp quản được, không phải hỏi lại.
> Luật làm việc: [../AGENTS.md](../AGENTS.md) · Lộ trình: [roadmap-24-days.md](roadmap-24-days.md)

---

## 1. Tóm tắt

| | |
|---|---|
| Mục tiêu | ELT thị trường IT Việt Nam: **skill nào hot, lương theo level/skill, công ty nào tuyển nhiều** |
| Nguồn | TopDev (ITviec/TopCV/JobStreet bị Cloudflare 403) |
| Đường đi | sitemap → JSON-LD → MinIO (JSONL) → Postgres `raw` (JSONB) → dbt staging → (chưa) dims/facts/marts |
| Chạy thật | `launchd` 7:00 sáng hằng ngày, $0/tháng; hoặc `make ingest` |
| Trạng thái | Ingestion + loader + staging + CI + ops xong; **chưa có output phân tích** |

---

## 2. Bản đồ mã nguồn

| File | LOC | Vai trò |
|---|---|---|
| `ingestion/config.py` | 52 | `Settings` (pydantic-settings, `.env`), `get_settings()`, `dsn` |
| `ingestion/explore.py` | 274 | Fetch + parse JSON-LD `JobPosting`; `job_id_from_url`; `_parse_salary/_location/_skills`; CLI thăm dò |
| `ingestion/filter.py` | 164 | Lọc IT: `NON_IT_KEYWORDS` → `IT_KEYWORDS`; bỏ dấu tiếng Việt |
| `ingestion/storage.py` | 132 | `ObjectStore` (boto3) + quy ước key |
| `ingestion/scrape.py` | 276 | Crawler: sitemap → slug-prefilter → fetch → parse → filter → MinIO; resume theo page |
| `ingestion/load.py` | 185 | JSONL → `raw.job_postings`, UPSERT `ON CONFLICT (source_id)`, `RETURNING (xmax=0)` |
| `ingestion/reclassify.py` | 91 | Áp lại filter trên partition đã crawl (không gọi mạng) |
| `ingestion/ensure_bucket.py` | 59 | Tạo bucket `raw` (idempotent) |
| `ingestion/log.py` | 98 | JSON log 1 dòng + `run_id` |
| `dbt/models/staging/stg_job_postings.sql` | 83 | JSONB → cột; `is_active`, `salary_mid`, `location`, `level` |
| `dbt/models/staging/stg_job_skills.sql` | 51 | unnest + alias → `skill`, `skill_raw` |
| `dbt/seeds/skill_aliases.csv` | 60 dòng | alias → canonical |
| `scripts/daily_pipeline.sh` | 111 | Docker → clock guard → scrape → load → dbt; log vào `logs/` |
| `scripts/com.tri121212.djm-daily.plist` | — | launchd job 7:00 |
| `Makefile` | 88 | 20 target; `RUN_ID` chung; `make ingest` |
| `.github/workflows/ci.yml` | 94 | lint+pytest · dbt build trên Postgres 16 |
| `tests/` (7 file) | 587 | 66 pytest |
| `tests/fixtures/ci_raw_sample.sql` | — | 3 payload mẫu cho CI (alias/location/level/salary) |
| `docker-compose.yml` | 44 | postgres:16 (5433) + MinIO (9000/9001) |
| `docker/init/*.sql` | 2 file | schema `raw`/`analytics`, DDL `raw.job_postings` |

**Tài liệu:** `README.md` · `docs/day-03|04|05-report.md` · `docs/source-notes.md` · `docs/study-notes-qa.md` (223 dòng Q&A) · `docs/roadmap-24-days.md`.

---

## 3. Kiến trúc

**Hiện tại (as-built):** điều phối bằng launchd, **không** phải Airflow.

```
launchd 7:00 ─► scripts/daily_pipeline.sh
                 ├─ Docker Desktop + compose up (pg 5433, minio 9000/9001)
                 ├─ clock guard (host ↔ container lệch >600s → chờ, rồi restart Docker)
                 ├─ make scrape    → TopDev → MinIO raw/
                 ├─ make load      → raw.job_postings (JSONB, UPSERT)
                 └─ make dbt-build → analytics_staging.stg_* (view) + 18 test
```

**Mục tiêu (chưa xây):** dims → facts → marts → Metabase; Airflow thay launchd; Great Expectations.

---

## 4. Luồng dữ liệu & quy ước object

```
sitemap page N (20 URL)  https://topdev.vn/sitemap/jobs_desc_en_page_{N}.xml
  │ slug-prefilter (loại sales/kế toán TRƯỚC khi gọi mạng)
  ▼
detail page → JSON-LD JobPosting → dict 28 field
  │ classify(title, skills): non_it:<kw> → reject · match:<kw> → giữ
  ▼
s3://raw/jobs/dt=YYYY-MM-DD/page=NNN.jsonl       chỉ job IT
s3://raw/html/dt=YYYY-MM-DD/<source_id>.html.gz  archive để re-parse
s3://raw/_rejects/dt=/page=NNN.jsonl             audit filter
s3://raw/_state/dt=/pages_done.json              resume + failed_pages
s3://raw/_meta/dt=/run_summary.json              pages_ok, jobs_seen, jobs_it…
```

Hiện có **705 object**: `jobs/` 285 · `_rejects/` 280 · `html/` 134 · `_state/` 3 · `_meta/` 3.

---

## 5. Mô hình dữ liệu

`raw.job_postings`: `source_id PK` · source · dt · company_id · title · company · is_it_job ·
filter_reason · **payload JSONB** · crawled_at · first_seen_at · last_seen_at (+ index dt, source).

| Model | Grain | Ghi chú |
|---|---|---|
| `stg_job_postings` (view) | 1 dòng/posting | typed columns + `is_active`, `salary_mid`, `location`, `level` |
| `stg_job_skills` (view) | 1 dòng/(posting, skill) | `skill` canonical + `skill_raw` |
| `skill_aliases` (seed) | 1 dòng/alias | join bằng `lower(skill_raw)` |

**18 dbt test:** unique/not_null `source_id`; not_null title/company/is_active/location/level/skill;
accepted_values currency / location (5) / level (6); relationships skills→postings;
`dbt_utils.unique_combination_of_columns(source_id, skill)`; source freshness warn 2 ngày / error 7 ngày.

---

## 6. Dữ liệu hiện có (2026-12-01)

| Chỉ số | Giá trị |
|---|---|
| Posting | 77 · active 63 (82%) · thoả thuận 51 (66%) · có `salary_mid` 22 |
| Công ty phân biệt | 37 |
| Ngày đăng | 2026-11-16 → 2026-12-01 |
| Skill | 275 dòng · **117** phân biệt |
| Top skill | Python 11 · Java 8 · Oracle 8 · Business Analyst 7 · PostgreSQL 7 · SQL 7 |
| Location | Hà Nội 44 · HCM 30 · Tỉnh khác 3 |
| Level | Unknown 64 · Senior 10 · Junior 2 · Fresher 1 |
| Top công ty | MBBANK 13 · MobiFone IT 8 · VIVAS 4 · … |
| DB size | 9,5 MB |

**Lỗi đã phát hiện — `dt` bị ghi đè khi upsert:**

```sql
first_seen |    dt       | count
2026-11-26 | 2026-11-26  |  45
2026-11-26 | 2026-12-01  |  16   ← bị dời ngày
2026-11-30 | 2026-12-01  |  16   ← bị dời ngày, partition 30/11 biến mất khỏi DB
```

---

## 7. Quyết định thiết kế

| Quyết định | Lý do | Hệ quả |
|---|---|---|
| JSON-LD thay scrape CSS | schema.org ổn định, không vỡ khi đổi UI | phụ thuộc TopDev giữ JSON-LD |
| TopDev thay ITviec/TopCV | 2 nguồn kia 403 Cloudflare | độc nguồn |
| Raw = JSONB | re-parse khi parser đổi | phải giữ HTML archive |
| Khoá = id số cuối URL | ổn định, chống trùng; `identifier.value` là company id | README cũ ghi sai "sha256(url)" |
| MinIO thay file local | mô phỏng S3, cùng code lên cloud | thêm service phải chạy |
| Tách schema raw / analytics | dbt không ghi vào raw | thêm `analytics_staging` |
| Chuẩn hoá ở dbt (seed alias, location, level) | sửa rule = `dbt build` lại | payload cũ giữ giá trị cũ |
| `level` suy từ title | nguồn không có field | 83% Unknown |
| launchd thay server | $0 | chỉ chạy khi máy thức |
| Log JSON + `run_id` | điều tra buổi sáng bằng `jq` | — |
| `dt` = lần thấy gần nhất (hiện tại) | — | **sai cho time-series → phải sửa** |

---

## 8. Nguồn dữ liệu & bộ lọc

- **Khảo sát nguồn:** ITviec / TopCV / JobStreet → 403 Cloudflare; TopDev `robots.txt Allow`, trang chi tiết 200, có JSON-LD.
- **Khám phá:** sitemap index **480 trang × 20 URL ≈ 9.600 job**; URL `detail-jobs/<slug>-<job_id>`; `/it-jobs` là Next.js client-render → không dùng.
- **Field map:** `title` → title; `hiringOrganization.name` → company; `jobLocation.address.{addressLocality,addressRegion,addressCountry}` → `location_*`; `baseSalary` → `salary_min/max/currency/unit/is_negotiable`; `skills` → `skills`; `datePosted`/`validThrough`; `description` → html/text; `employmentType`; `industry`.
- **Filter:** negative keyword trên title trước, rồi positive trên title+skills; lý do lưu `filter_reason` + `_rejects/`.
- **Đo được:** 4.000 posting → 61 job IT (~1,5%); audit 3.411 title bị loại, ~1% nghi false-negative (chủ yếu "sales engineer").
- **Coverage:** mỗi ngày chỉ trang 1–40 (800 posting, job mới); backfill một lần 200 trang ngày 26/11.

---

## 9. Cấu hình & môi trường

| Biến | Default | Ghi chú |
|---|---|---|
| `POSTGRES_HOST/PORT/USER/PASSWORD/DB` | localhost/**5433**/djm/djm_dev_password/jobmarket | 5432 hay bị chiếm |
| `S3_ENDPOINT` / `S3_BUCKET` | http://localhost:9000 / raw | MinIO |
| `AWS_ACCESS_KEY_ID/SECRET/REGION` | minioadmin/minioadmin/us-east-1 | |
| `MINIO_ROOT_USER/PASSWORD`, `MINIO_API_PORT/CONSOLE_PORT` | minioadmin / 9000 / 9001 | |
| `RUN_ID` | tự sinh | Makefile + daily script export |
| `LOG_LEVEL` / `PAGES` | INFO / 20 (make), 40 (daily) | |

**Đặc thù macOS:** Python 3.12 `/opt/homebrew/bin/python3.12`; Docker Desktop bắt buộc; repo phải
ngoài `~/Documents` (TCC → `exit 126`); **không `mv` project** sau khi tạo venv (shebang tuyệt đối).

**Workaround của harness cũ cần rà:** `DOCKER_CONFIG=.docker` + `bin/docker-credential-null`,
`PRE_COMMIT_HOME=.cache/pre-commit`, image MinIO `pgsty/minio` (không phải `minio/minio` chính chủ).

---

## 10. Lệnh

```bash
make up / down / restart          # docker compose
make install                      # .venv + deps
make ingest PAGES=20              # bucket → scrape → load → dbt (1 RUN_ID)
make scrape / load / dbt-build    # từng bước
make scrape-dry                   # xem sẽ crawl gì, không gọi mạng
make load ALL=1                   # mọi partition
make psql                         # psql trong container
make test / lint / fmt            # pytest / ruff
make dbt-docs                     # ⚠️ đang hỏng (cd dbt 2 lần)
.venv/bin/python -m ingestion.reclassify --date 2026-11-26
.venv/bin/python -m ingestion.explore --sitemap-page 1 --limit 5
```

---

## 11. Vận hành

- **Lịch:** launchd 7:00 hằng ngày; `launchctl kickstart -k gui/$(id -u)/com.tri121212.djm-daily` chạy ngay; `bootout` gỡ. Missed run chạy bù khi máy thức; tắt máy hẳn thì mất.
- **Log:** `logs/pipeline-YYYY-MM-DD.log` (JSON 1 dòng), `logs/launchd.{out,err}.log`.
  ```bash
  jq -c 'select(.event|startswith("load."))' logs/pipeline-*.log
  jq -c 'select(.run_id=="20261201T025617Z-96243")' logs/pipeline-2026-12-01.log
  ```
- **Sự cố đã gặp:** ① `exit 126` do TCC → chuyển repo ra `~/Projects`; ② Keychain chặn pull → credential helper null; ③ Docker VM clock lệch sau wake → `RequestTimeTooSkewed` → clock guard; ④ venv hỏng sau khi move → tạo lại.
- **Hiện trạng:** launchd `runs=5`, `last exit code=0`; container healthy.

---

## 12. CI

| Job | Nội dung | Thời gian |
|---|---|---|
| `Lint + pytest` | ruff check + format check + 66 pytest (pip cache) | ~30s |
| `dbt build` | Postgres 16 service → `docker/init/*` + fixture → `dbt deps && dbt build` | ~30s |

Trigger: push `main`, PR, `workflow_dispatch`; cancel run cũ. **Run #1 SUCCESS 1m02s.**
Không cover: loader↔MinIO, crawl thật, source freshness, coverage gate.

---

## 13. Kiểm thử

- **66 pytest:** parse/salary 15 · filter 7 (+param) · load helpers 3 · log 8 · scrape 5 · storage 3 · smoke 1.
- **Coverage:** `filter.py` 100%, `explore.py` 62% (CLI/fetch/sitemap chưa test — dưới mục tiêu 80%).
- **dbt:** 21 node (1 seed + 2 model + 18 test), `PASS=21`.
- **Thiếu:** test tích hợp loader↔Postgres, crawl end-to-end.

---

## 14. Tài liệu: độ mới & lệch

| Tài liệu | Lệch so với code |
|---|---|
| README | status "ngày 6"; **sai** "sha256(url)"; vẽ Airflow/Metabase như đã có; nhắc `minio-init` không tồn tại |
| roadmap | không có checkbox tiến độ |
| day-03/04 report | 42/45 test (nay 66); 61 dòng (nay 77) |
| day-05 report | 12 test/PASS=14 (nay 18/21); mục "Ngày 6" thực chất là ngày 9 |
| study-notes-qa | dừng ở Ngày 5 |
| source-notes | ✅ khớp code |

---

## 15. Nợ kỹ thuật

**P0:** ① `dt` bị ghi đè khi upsert (có bằng chứng ở mục 6); ② page done dù còn URL lỗi → mất dữ liệu
im lặng; ③ chưa có dims/facts/marts; ④ volume 77 dòng + coverage 40/480 trang; ⑤ `dbt source
freshness` không chạy ở đâu.

**P1:** ⑥ `make dbt-docs` hỏng; ⑦ `ensure_bucket` bỏ qua `Settings`; ⑧ `config.sitemap_page_url` chết
+ URL hardcode trong `explore.py`; ⑨ `structlog` chỉ smoke-test import; ⑩ `reclassify` không cập nhật
Postgres; ⑪ thiếu test DB cho loader; ⑫ coverage 62%; ⑬ `level` 83% Unknown; ⑭ `PYTHON` hardcode.

**P2:** ⑮ README drift; ⑯ thiếu `docs/day-06-report.md`; ⑰ `.gitkeep` thừa; ⑱ không có LICENSE;
⑲ image MinIO không chính chủ.

---

## 16. Điểm kể chuyện (phỏng vấn)

1. Chọn nguồn bằng thực nghiệm: 3 nguồn 403 Cloudflare → TopDev JSON-LD, 9.600 URL từ sitemap.
2. Idempotent 3 tầng: partition `dt`, resume theo page, upsert theo `source_id` (`0 inserted` khi chạy lại).
3. Đo chất lượng filter: mật độ IT 1,5%; audit 3.411 title, ~1% false-negative; v2 tăng precision.
4. Vận hành thật: launchd 7h, $0/tháng, log JSON + `run_id`; xử lý sự cố clock skew của Docker VM.
5. Kiểm soát chất lượng ở CI: 66 pytest + 21 dbt node trên Postgres thật, ~1 phút/push.

---

## 17. Việc tiếp theo

1. **Chốt 3 quyết định:** `first_seen_dt`? · backfill 480 trang? · bỏ `structlog`?
2. **Phase 0:** sửa `make dbt-docs`, README drift, nối freshness vào `make`/CI, dọn `.gitkeep`.
3. **Phase 1:** sửa semantics `dt`, retry URL lỗi, test loader trên DB, backfill một lần.
4. **Phase 2:** ngày 9 dims → 10 facts → 11 marts (+1 incremental) → 12 docs/lineage.
5. **Phase 3:** Airflow (13–15) → Metabase (16) → quality/freshness (17) → README final (18).
6. **Phase 4:** streaming (19–22) → portfolio (24).
