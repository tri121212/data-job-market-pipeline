# Hồ sơ kỹ thuật — Data Job Market Pipeline

> Cập nhật: 2026-12-01 · Tiến độ & quyết định: [../STATUS.md](../STATUS.md) · Luật làm việc: [../AGENTS.md](../AGENTS.md)
> Mục đích: đọc 10 phút là tiếp quản được. Lộ trình gốc: [roadmap-24-days.md](roadmap-24-days.md).

## 1. TL;DR

| | |
|---|---|
| Mục tiêu | Trả lời: **skill nào hot · lương theo level/skill · công ty nào tuyển nhiều** (thị trường IT VN) |
| Nguồn | TopDev (ITviec/TopCV/JobStreet bị Cloudflare 403) |
| Luồng | sitemap → JSON-LD → MinIO JSONL → Postgres `raw` (JSONB) → dbt staging → dimensions → facts → marts phân tích |
| Chạy thật | `launchd` 7:00 hằng ngày, $0/tháng · hoặc `make ingest` |
| Đã có | ingestion, loader idempotent, 2 staging model, 4 dimension, 2 fact, 4 mart, 56 dbt test, 75 pytest (gồm test Postgres khi cấu hình DSN), CI xanh, log JSON |
| Chưa có | kiểm chứng exactly-once end-to-end (project 2) |

## 2. Kiến trúc hiện tại

```
launchd 7:00 ─► scripts/daily_pipeline.sh
                 ├─ Docker Desktop + compose up        (pg 5433 · minio 9000/9001)
                 ├─ clock guard                         (host ↔ container lệch >600s → chờ/restart)
                 ├─ make scrape  → TopDev → MinIO raw/
                 ├─ make load    → raw.job_postings     (JSONB, UPSERT theo source_id)
                 └─ make dbt-build → analytics_staging.stg_* (view) + 19 test
```

Điều phối hằng ngày là **launchd**; Airflow đã có DAG chạy thủ công, chưa thay lịch launchd.

**Quy ước object** (bucket `raw`, hiện 705 object):

```
jobs/dt=YYYY-MM-DD/page=NNN.jsonl       285 file — chỉ job IT đã lọc
html/dt=YYYY-MM-DD/<source_id>.html.gz  134 file — archive để re-parse
_rejects/dt=/page=NNN.jsonl             280 file — audit filter (title + reason)
_state/dt=/pages_done.json                3 file — resume theo page
_meta/dt=/run_summary.json                3 file — pages_ok, jobs_seen, jobs_it
```

**Luồng một trang:** sitemap (20 URL) → slug-prefilter (loại sales/kế toán **trước** khi gọi mạng)
→ fetch (1 req/s, retry backoff) → parse JSON-LD → `classify(title, skills)` → ghi MinIO.

## 3. Dữ liệu hiện có

> Bảng dưới là ảnh chụp **01/12 trước backfill**. Ngày 02/12 sau load: 104 posting (87 active, 52 công ty), 337 dòng skill, 139 skill phân biệt; xem [báo cáo Phase 1](phase-01-report.md).

| Chỉ số | Giá trị |
|---|---|
| Posting | 77 · active 63 (82%) · lương thoả thuận 51 (66%) · có `salary_mid` 22 |
| Công ty / skill | 37 công ty · 275 dòng skill · **117** skill phân biệt |
| Ngày đăng | 2026-11-16 → 2026-12-01 · DB 9,5 MB |
| Top skill | Python 11 · Java 8 · Oracle 8 · Business Analyst 7 · PostgreSQL 7 · SQL 7 |
| Location | Hà Nội 44 · HCM 30 · Tỉnh khác 3 |
| Level | Unknown 64 · Senior 10 · Junior 2 · Fresher 1 |

**Bằng chứng lịch sử lỗi `dt` trước Phase 1:** `dt = EXCLUDED.dt` khi upsert nên job thấy lại sẽ bị dời ngày — partition 30/11
biến mất khỏi DB:

```sql
first_seen |    dt       | count
2026-11-26 | 2026-11-26  |  45
2026-11-26 | 2026-12-01  |  16   ← bị dời
2026-11-30 | 2026-12-01  |  16   ← bị dời
```

## 4. Mô hình dữ liệu

**`raw.job_postings`**: `source_id PK` · source · dt · first_seen_dt · company_id · title · company · is_it_job ·
filter_reason · **payload JSONB** · crawled_at · first_seen_at · last_seen_at (+ index dt, source).
DDL trùng ở [../ingestion/load.py](../ingestion/load.py) và [../docker/init/02_raw_job_postings.sql](../docker/init/02_raw_job_postings.sql).

| Model (view, schema `analytics_staging`) | Grain | Cột đáng chú ý |
|---|---|---|
| `stg_job_postings` | 1 dòng/posting | `is_active`, `salary_mid`, `location` (Hà Nội/HCM/Remote/Tỉnh khác/Unknown), `level` (Intern/Fresher/Junior/Mid/Senior/Unknown) |
| `stg_job_skills` | 1 dòng/(posting, skill) | `skill` canonical + `skill_raw` |
| `skill_aliases` (seed) | 1 dòng/alias | `js→JavaScript`, `k8s→Kubernetes`, `PostgreSql→PostgreSQL`… (60 dòng) |

**18 dbt test:** unique/not_null `source_id`; not_null title/company/is_active/location/level/skill;
accepted_values currency/location(5)/level(6); relationships skills→postings;
`dbt_utils.unique_combination_of_columns(source_id, skill)`; source freshness warn 2 ngày / error 7 ngày.

## 5. Quyết định thiết kế

| Quyết định | Lý do | Cái giá |
|---|---|---|
| JSON-LD thay scrape CSS | schema.org ổn định, không vỡ khi đổi UI | phụ thuộc TopDev giữ JSON-LD |
| TopDev thay ITviec/TopCV | 2 nguồn kia 403 Cloudflare | độc nguồn |
| Raw = JSONB | re-parse không cần crawl lại | phải giữ HTML archive |
| Khoá = id số cuối URL | ổn định, chống trùng; `identifier.value` là **company id** | README cũ ghi sai "sha256(url)" |
| Chuẩn hoá ở dbt, không ở loader | đổi rule = `dbt build` lại | payload cũ giữ giá trị cũ |
| `level` suy từ title | nguồn không có field level | 83% Unknown |
| launchd thay server | $0, không cần hạ tầng | chỉ chạy khi máy thức |
| Log JSON 1 dòng + `run_id` | điều tra buổi sáng bằng `jq` | — |

## 6. Nguồn dữ liệu & filter

- **Khảo sát:** ITviec/TopCV/JobStreet 403 Cloudflare; TopDev `robots.txt Allow`, chi tiết trả 200, có JSON-LD.
- **Khám phá:** sitemap **480 trang × 20 URL ≈ 9.600 job**; `/it-jobs` là Next.js client-render nên bỏ.
- **Field map:** `hiringOrganization.name→company`; `jobLocation.address.{Locality,Region,Country}→location_*`;
  `baseSalary→salary_*`; `skills`; `datePosted/validThrough`; `description→html/text`; `employmentType`; `industry`.
- **Filter:** negative keyword (title) trước → positive (title+skills); bỏ dấu tiếng Việt; lý do lưu `filter_reason` + `_rejects/`.
- **Đo được:** 4.000 posting → 61 job IT (~1,5%); audit 3.411 title bị loại, ~1% nghi false-negative ("sales engineer").
- **Coverage:** mỗi ngày chỉ trang 1–40 (800 posting mới); backfill 200 trang một lần ngày 26/11.

## 7. Môi trường & cấu hình

| Biến | Default |
|---|---|
| `POSTGRES_HOST/PORT/USER/PASSWORD/DB` | localhost/**5433**/djm/djm_dev_password/jobmarket |
| `S3_ENDPOINT` / `S3_BUCKET` | http://localhost:9000 / raw |
| `AWS_*` / `MINIO_ROOT_*` | minioadmin / minioadmin |
| `RUN_ID` (Makefile + daily script export) · `LOG_LEVEL` · `PAGES` | tự sinh · INFO · 20 (make), 40 (daily) |

**Đặc thù macOS:** Python 3.12 `/opt/homebrew/bin/python3.12` · Docker Desktop bắt buộc · repo phải
**ngoài `~/Documents`** (TCC → `exit 126`) · **không `mv` project** sau khi tạo venv (shebang tuyệt đối).

**Workaround harness cũ cần rà:** `DOCKER_CONFIG=.docker` + `bin/docker-credential-null`,
`PRE_COMMIT_HOME=.cache/pre-commit`, image MinIO `pgsty/minio` (không phải `minio/minio` chính chủ).

## 8. Lệnh

```bash
make up / down / restart     # docker compose
make install                 # .venv + deps
make ingest PAGES=20         # bucket → scrape → load → dbt (1 RUN_ID chung)
make scrape / load / dbt-build / scrape-dry
make load ALL=1              # mọi partition
make psql                    # psql trong container
make test / lint / fmt
make dbt-freshness           # kiểm tra độ mới nguồn raw
make dbt-docs                # tạo và phục vụ tài liệu dbt
.venv/bin/python -m ingestion.reclassify --date 2026-11-26   # áp lại filter, không gọi mạng
.venv/bin/python -m ingestion.explore --sitemap-page 1 --limit 5
```

## 9. Vận hành

Ngày 12/12: lượt 7h lỗi đồng hồ MinIO và SMTP DNS; chạy lại thành công, DB 126 tin. Phép đo đồng hồ phát hiện lệnh Docker chậm; SMTP retry chỉ trước khi gửi thư. Giới hạn và bằng chứng tại [báo cáo sự cố](pipeline-recovery-2026-12-12.md).

Ngày 11/12: crawler dừng sớm sau ba lỗi kết nối sitemap liên tiếp, giữ trạng thái để retry; chưa xác định nguyên nhân sâu lỗi HTTPS ngày 10/12. Xem [báo cáo sự cố](pipeline-recovery-2026-12-11.md).

Ngày 09/12: lượt 7h lỗi lệch giờ MinIO; lượt chạy lại không hoàn tất vì ba sitemap TopDev lỗi HTTPS. Kiểm tra đồng hồ dừng khi không đo được và thử đọc MinIO có ký trước crawl; không đảm bảo đồng hồ ổn định suốt lượt chạy. Xem [báo cáo sự cố](pipeline-recovery-2026-12-09.md).

- **Lịch:** launchd 7:00; `launchctl kickstart -k gui/$(id -u)/com.tri121212.djm-daily` chạy ngay; `bootout` gỡ.
  Missed run chạy bù khi máy thức; tắt máy hẳn thì mất.
- **Log:** `logs/pipeline-YYYY-MM-DD.log` (JSON 1 dòng), `logs/launchd.{out,err}.log`.
  ```bash
  jq -c 'select(.event|startswith("load."))' logs/pipeline-*.log
  jq -c 'select(.run_id=="<id>")' logs/pipeline-2026-12-01.log
  ```

| Sự cố đã gặp | Xử lý |
|---|---|
| `exit 126` khi launchd chạy | TCC chặn `~/Documents` → chuyển repo ra `~/Projects` |
| Pull image lỗi Keychain | credential helper null (`bin/docker-credential-null`) |
| `RequestTimeTooSkewed` sau khi máy wake | clock guard: chờ VM sync, restart Docker nếu cần |
| Venv hỏng sau khi move | xoá `.venv`, tạo lại bằng `python3.12 -m venv` |

## 10. CI & kiểm thử

| Job CI | Nội dung | Thời gian |
|---|---|---|
| Lint + pytest | ruff check + format check + pytest (test Postgres chạy riêng ở job dbt) | ~30s |
| dbt build | Postgres 16 service + `docker/init/*` + fixture 3 payload → `dbt deps && dbt build` | ~30s |

Trigger: push `main`, PR, `workflow_dispatch`; cancel run cũ. **Run #1 và #2 đều SUCCESS.**
Không cover: loader↔MinIO, crawl thật, freshness của dữ liệu thật, coverage gate. CI kiểm tra freshness trên fixture mới tạo.

**75 pytest:** có 1 test tích hợp Postgres chạy khi cấu hình `TEST_POSTGRES_DSN`; CI chạy test đó trong job dbt.
Coverage: `filter.py` **100%**, `explore.py` **62%** (CLI/fetch chưa test, mục tiêu roadmap 80%).
**dbt:** 69 node (1 seed + 12 model + 56 test), `PASS=69`.

## 11. Nợ kỹ thuật

**P0**

1. `dt` là partition mới nhất theo ngày; `first_seen_dt` giữ partition sớm nhất đã thấy. Replay partition cũ không thay payload của partition mới hơn; `last_seen_at` vẫn cập nhật khi replay. Không dùng `dt` cho time-series.
2. Đã lưu URL lỗi để chạy lại theo partition; các trang cũ không lưu URL lỗi cần kiểm tra lại. Chạy lại partition cũ phải chỉ rõ `--date`.
3. Đã có dimensions, facts, marts và tài liệu dbt; Airflow đã có DAG thủ công; dashboard còn ở roadmap.
4. DB có 104 dòng tại thời điểm backfill; 283 sitemap XML rỗng vẫn nằm trong state cũ. Code mới phân biệt rỗng hợp lệ với XML lỗi; state cũ chỉ thay đổi khi chạy lại partition. Volume còn hạn chế.
5. `dbt source freshness` đã nối vào daily script; lượt launchd ngày 03/12 PASS.

**P1:** `ensure_bucket` bỏ qua `Settings` · `config.sitemap_page_url` chết +
URL hardcode trong `explore.py` · `reclassify` không cập nhật Postgres ·
coverage 62% · `level` 83% Unknown · `PYTHON` hardcode trong Makefile.

**P2:** thiếu `docs/day-06-report.md` · không có LICENSE.

## 12. Tiếp theo

1. Ba quyết định đã chốt ở [../STATUS.md](../STATUS.md) mục 4.
2. Phase 0: đã sửa `make dbt-docs`, README drift, nối freshness vào Makefile/CI và dọn `.gitkeep` thừa.
3. Phase 1: sửa semantics `dt`, retry URL lỗi, test loader trên Postgres, backfill một lần.
4. Phase 2: ngày 9 dims → 10 facts → 11 marts (+1 incremental) → 12 docs/lineage.
5. Phase 3–4: Airflow → Metabase → quality → streaming → portfolio.

## 13. Phase 1 đã thực hiện

- Migration chạy trong loader; 77/77 dòng cũ có `first_seen_dt`. Ngày partition sớm nhất trong MinIO khớp `first_seen_at` theo giờ Việt Nam cho cả 77 dòng trước backfill.
- `first_seen_dt` là ngày partition sớm nhất đã quan sát, không phải ngày đăng. Upsert partition cũ hơn có thể điều chỉnh ngày về trước.
- Retry URL lỗi: chạy lại cùng `--date`; danh sách URL lỗi lưu trong `_state/`. Các partition trước ngày hiện tại không tự retry trong daily script.
- Test tích hợp tạo/xoá database thử riêng: `TEST_POSTGRES_DSN=... make test`. CI chạy test này trên Postgres service.
- Đã kiểm tra 480 trang (197 có URL, 283 XML rỗng xác nhận lần hai). 283 trang rỗng còn trong failed_pages; DB 104 posting. Xem [phase-01-report.md](phase-01-report.md).

## 14. Dimensions ngày 9

Bốn bảng `analytics_marts.dim_company`, `dim_skill`, `dim_location`, `dim_date` đã build và có test unique/not-null trên khóa. Company dùng source + company_id; nếu thiếu ID thì dùng tên đã chuẩn hóa làm fallback. Skill và location dùng giá trị staging; date bao phủ first_seen, posted và valid_through. Chi tiết số liệu và giới hạn: [day-09-report.md](day-09-report.md). Facts và quan hệ fact–dim thuộc ngày 10.

## 15. Facts ngày 10

`fct_job_postings` có một dòng/job và khóa đến company, location, date; `fct_job_skills` có một dòng/(job, skill). Đã test grain, khóa và quan hệ. Xem [day-10-report.md](day-10-report.md).

## 16. Marts ngày 11

Skill demand dùng first_seen_dt cho cửa sổ 7/30 ngày; salary nhóm riêng theo currency và salary_unit; top companies đếm job và skill. `mart_job_first_seen` incremental theo last_seen_at, có test đối chiếu facts. Mô hình giả định timestamp cập nhật không lùi; nếu lệch cần full refresh. Chi tiết: [day-11-report.md](day-11-report.md).

## 17. Tài liệu dbt ngày 12

`dbt docs generate` tạo catalog trong `dbt/target/` (không commit); `make dbt-docs` tạo và phục vụ trang docs. 12 model có mô tả và lineage trong manifest. Xem [day-12-report.md](day-12-report.md).

## Airflow ngày 13

Đã thêm profile Compose `airflow`, PostgreSQL metadata riêng, image Airflow và DAG `job_market_pipeline` chạy **thủ công**. DAG gọi crawler một trang → loader → dbt deps, freshness và build; ngày thực thi/backfill theo `ds` thuộc ngày 14. Đã chạy DAG thành công; trang sitemap đã được xử lý trước nên task scrape không tải trang mới. Xem [báo cáo ngày 13](day-13-report.md). launchd vẫn là lịch 7:00; không chạy DAG thủ công cùng lúc với launchd vì chưa có khóa liên tiến trình.

`make airflow-up` tạo `.env.airflow` chứa mật khẩu ngẫu nhiên và bật profile; `make airflow-down` chỉ dừng các dịch vụ Airflow. `.env.airflow` bị gitignore và cần giữ riêng. Web UI dự kiến ở `http://localhost:8080`. Không xóa volume metadata khi dừng dịch vụ.

## Ngày 14 — replay theo ngày

DAG truyền `{{ ds }}` theo múi giờ Việt Nam cho cả hai bước. Ngày hiện tại được crawl; ngày cũ chỉ được load lại khi đã có partition `jobs/dt=.../` trong MinIO; ngày tương lai hoặc partition cũ không tồn tại báo lỗi. Replay partition cũ giữ payload và `dt` mới nhất, nhưng cập nhật `last_seen_at`.

DAG giữ `schedule=None`, `catchup=False`, `max_active_runs=1`: chạy thủ công từng ngày, tránh thay lịch launchd 7:00. `catchup=True` và lịch tự động để ngày 15, sau khi giải quyết chạy chồng với launchd. Dữ liệu crawl mới không thể tái tạo snapshot lịch sử. `airflow dags test` phải dùng metadata Airflow **riêng**, không dùng scheduler thật: xem sự cố và phép kiểm tra trong [day-14-report.md](day-14-report.md).

## Ngày 15 — lịch và retry (một phần)

DAG mặc định không có lịch; nếu `DJM_AIRFLOW_ENABLE_SCHEDULE=1` trong môi trường Airflow, lịch dự kiến là 23:00 giờ Việt Nam, `catchup=False`, tối đa một DAG run, mỗi task retry tối đa 3 lần sau 5 phút. Lịch chưa bật, launchd 7:00 vẫn hoạt động. Chỉ cân nhắc bật sau khi ngăn chạy đồng thời với launchd và kiểm chứng môi trường; lịch Airflow không thay thế clock guard của daily script. Gmail đã cấu hình và chủ dự án xác nhận nhận cảnh báo lỗi sau ba lần retry trong phép thử cô lập.

SLA của task dbt cuối DAG được đặt 1 giờ tính từ thời điểm logic của lượt chạy theo lịch. SLA Airflow 2.9 không áp dụng cho lượt chạy thủ công và có giới hạn với task chưa từng thành công; đã kiểm chứng scheduler với DAG thử và SMTP giả trong PostgreSQL cô lập; chưa thử SLA của DAG thật hoặc email SLA qua Gmail. Lịch 23:00 vẫn tắt.

### Cảnh báo email Airflow

Khi cấu hình `DJM_ALERT_EMAIL`, các task DAG gửi email nếu thất bại sau khi hết retry; không gửi lúc retry. Dùng SMTP của Airflow, cấu hình Gmail tại `.env.airflow` như [báo cáo ngày 15](day-15-report.md). Gmail đã được cấu hình; chủ dự án xác nhận đã nhận thư thử và cảnh báo từ task thất bại sau ba lần retry cô lập. Cảnh báo này **không bao phủ job launchd 7:00**, lỗi scheduler ngừng hoặc máy tắt. Airflow 2.9 hỗ trợ cấu hình SMTP bằng biến môi trường; cách cấu hình này được cảnh báo sẽ ngừng hỗ trợ trong Airflow 3.

### Kiểm chứng SLA và khóa — 03/12/2026

Scheduler LocalExecutor, PostgreSQL và SMTP giả trong môi trường cô lập ghi nhận 2 SLA miss, cả 2 thông báo đã gửi, và SMTP nhận 2 thư; task thử dùng SLA 5 giây, không chạy ingestion. Đây không phải phép thử SLA 1 giờ của DAG thật. Lịch 23:00 vẫn tắt.

Một PostgreSQL tạm xác nhận advisory lock được chia sẻ giữa host và container: host lấy khóa, container không lấy được đến khi kết nối host đóng. Đây chỉ là nguyên mẫu; chưa tích hợp khóa vào launchd hoặc DAG. DAG có nhiều task nên phải bảo vệ trọn lượt chạy, kể cả khoảng giữa các task; mất kết nối PostgreSQL, restart Docker và kết thúc tiến trình là các tình huống cần xử lý trước khi bật lịch.

## Ngày 16 — Metabase (hoàn tất)

Metabase chạy profile riêng, chỉ nghe 127.0.0.1:3000, dùng PostgreSQL metadata riêng; dữ liệu mart đọc bằng role djm_metabase_reader. Ba câu hỏi và một dashboard đã tạo và kiểm tra trên giao diện cục bộ; ảnh minh họa lưu tại `docs/metabase-dashboard.png` và hiển thị trong README. Script `make metabase-dashboard` có thể dựng lại định nghĩa sau khi tạo admin; đã kiểm chứng trên Metabase mới với metadata cô lập: 3 biểu đồ có 12, 15, 15 dòng khớp SQL; chạy lại không tạo bản trùng. Cấu hình riêng tại .env.metabase, không đưa vào Git. Xem [báo cáo ngày 16](day-16-report.md).


## Ngày 17 — chất lượng và cảnh báo launchd

Pipeline kiểm tra số dòng raw từ 1 đến 1.000.000 (cấu hình `DJM_QUALITY_MAX_ROWS`), `max(last_seen_at)` không quá 24 giờ và số dòng nạp không giảm hơn 30% so với lượt thành công hôm trước. Nếu log hôm trước không có kết quả thành công thì bỏ qua so sánh và ghi rõ trong log. `last_seen_at` là thời gian loader cập nhật, có thể bị làm mới khi replay; đây không phải bằng chứng nguồn TopDev có dữ liệu mới.

Lỗi pipeline sau khi script khởi chạy kích hoạt email SMTP cấu hình ở `.env.airflow`, có bước lỗi, run_id và đường dẫn log; nếu gửi thất bại, lỗi gửi được ghi log và mã lỗi pipeline vẫn giữ nguyên. Khi máy tắt, launchd không chạy, thiếu Python hoặc mất mạng thì cơ chế này không đảm bảo gửi được cảnh báo. Không lưu mật khẩu lên repo. Chủ dự án đã xác nhận nhận email thử; pipeline cô lập với bước kiểm tra giả lập đã gọi SMTP thật ở chế độ thử. Chi tiết thử nghiệm tại [day-17-report.md](day-17-report.md).


## Ngày 18 — demo cô lập

`make demo` dùng hai container PostgreSQL và MinIO tạm với cổng localhost ngẫu nhiên; nạp ba tin giả vào MinIO và qua loader hiện có, chạy dbt và đối chiếu counts. Hai container được xóa sau lượt chạy; không dùng volume sản xuất. Cần Docker Desktop, Python 3.12 theo đường dẫn Makefile và mạng khi cài/tải lần đầu. Thử bản sao chưa có venv trên máy này mất 29 giây với cache thư viện và image sẵn; chưa đo lần tải lạnh. Demo không chạy crawl thật hoặc Metabase. Xem [báo cáo ngày 18](day-18-report.md).

## Ngày 19 — Kafka streaming

Project học tập độc lập nằm tại `crypto_streaming/`: Kafka KRaft một broker, producer đọc dữ liệu giao dịch công khai qua WebSocket và consumer CLI. Đã thử 15 sự kiện và đọc lại 10 sự kiện với key và timestamp; chưa có Spark, xử lý mất dữ liệu khi ngắt kết nối hoặc exactly-once. Xem [báo cáo ngày 19](day-19-report.md).

## Ngày 20 — Spark streaming

`crypto_streaming/stream_job.py` đọc Kafka, tính nến phút theo thời gian giao dịch UTC, ghi Parquet và checkpoint vào MinIO riêng. Đã thử dữ liệu giả và restart checkpoint; chưa kiểm chứng exactly-once toàn hệ thống hay xử lý sự kiện trễ 5 phút. Xem [báo cáo ngày 20](day-20-report.md).

## Ngày 21 — dữ liệu trễ và trùng

Job `crypto_streaming/reliable_job.py` đọc Kafka, ghi sự kiện và tổng hợp vào PostgreSQL streaming riêng bằng giao dịch và khóa duy nhất; checkpoint MinIO riêng. Đã thử trễ gần 6 phút, trùng và restart trên dữ liệu giả; chưa chứng minh exactly-once end-to-end. Output PostgreSQL độc lập với Parquet ngày 20. Xem [báo cáo ngày 21](day-21-report.md).

## Ngày 22 — dashboard streaming

Streamlit đọc bảng `stream_candles` từ PostgreSQL streaming, tự làm mới mỗi 30 giây khi mở phiên, biểu đồ OHLC và volume. Đã thử với dữ liệu giả và role chỉ đọc; hướng dẫn tại [README streaming](../crypto_streaming/README.md#ngày-22-dashboard-streaming), bằng chứng tại [báo cáo ngày 22](day-22-report.md). Không đọc Parquet ngày 20.
