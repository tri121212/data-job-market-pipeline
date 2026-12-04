# Data Job Market Pipeline

![CI](https://github.com/tri121212/data-job-market-pipeline/actions/workflows/ci.yml/badge.svg)

Pipeline ELT cho thị trường việc làm IT Việt Nam: TopDev → MinIO → PostgreSQL → dbt → Metabase.
Pipeline hiện chạy hằng ngày bằng launchd; dbt xây star schema và Metabase hiển thị dashboard cục bộ.
Xem tiến độ tại [STATUS.md](STATUS.md).

## Bài toán

Thị trường IT Việt Nam đổi liên tục: kỹ năng nào đang lên, mức lương theo level ra sao, công ty nào
tuyển mạnh — nhưng dữ liệu đó nằm rải rác trong hàng trăm tin tuyển dụng, mỗi ngày một khác và không
ai tổng hợp lại. Pipeline này crawl tin IT từ **TopDev** mỗi sáng, giữ nguyên payload gốc, rồi mô hình
hoá thành star schema để trả lời ba câu hỏi:

- **Skill**: kỹ năng nào xuất hiện trong nhiều tin nhất, đang tăng hay giảm so với tuần trước?
- **Lương**: dải lương theo level và theo kỹ năng là bao nhiêu, bao nhiêu tin thoả thuận?
- **Công ty**: công ty nào tuyển nhiều, tuyển ở đâu (Hà Nội / HCM / remote)?

Người dùng cuối là chính mình (và ai đang học/nhảy việc): chọn học gì tiếp theo, deal lương bao nhiêu.
Vì vậy dữ liệu phải **cập nhật hằng ngày mà không cần server** — xem mục launchd bên dưới.

## Kiến trúc hiện tại

```mermaid
flowchart LR
    L[launchd 7:00] --> A[TopDev sitemap]
    A -->|scrape JSON-LD| B[MinIO raw/]
    B -->|loader| C[(Postgres raw)]
    C -->|dbt| D[(staging)]
    D --> E[dimensions & facts]
    E --> F[marts phân tích]
    F --> G[Metabase]
    C --> H[kiểm tra chất lượng]
    H -->|lỗi| I[cảnh báo Gmail]
```

Dimensions, facts và marts đã có; Airflow hỗ trợ chạy thủ công và Metabase có dashboard cục bộ. Lịch Airflow 23:00 chưa bật.

> Nguồn dữ liệu: **TopDev** — ITviec và TopCV đều chặn bot bằng Cloudflare (403).
> Chi tiết khảo sát và field mapping: [docs/source-notes.md](docs/source-notes.md).

## CI

Mỗi push lên `main` và mỗi pull request chạy 2 job trên GitHub Actions
([.github/workflows/ci.yml](.github/workflows/ci.yml)):

| Job | Nội dung |
|---|---|
| **Lint + pytest** | `ruff check`, `ruff format --check`, `pytest -q` (~30s, không cần service) |
| **dbt build** | Postgres 16 service + `docker/init/*.sql` + fixture `tests/fixtures/ci_raw_sample.sql`, rồi `dbt deps`, `dbt build` và kiểm tra source freshness (1 seed + 12 model + 56 test) |

CI không crawl và không cần MinIO: raw zone được nạp 3 payload mẫu đúng shape TopDev, đủ để test
các quy tắc thật (alias skill, bucket `location`, `level` từ title, salary range/thoả thuận).

## Tech stack

| Layer | Tool |
|---|---|
| Ingestion | Python 3.12, requests / BeautifulSoup |
| Storage | MinIO (S3-compatible) |
| Warehouse | PostgreSQL 16 |
| Transformation | dbt (postgres adapter) |
| Orchestration | launchd 7:00; Airflow chạy thủ công |
| BI | Metabase cục bộ (Docker) |
| Quality | dbt tests, freshness và kiểm tra chất lượng hằng ngày |
| CI | GitHub Actions |

## Demo dữ liệu mẫu

Yêu cầu: macOS, Docker Desktop đang chạy, Python 3.12 tại `/opt/homebrew/bin/python3.12`, `make` và kết nối mạng để cài thư viện/tải image lần đầu. Trong thư mục dự án chạy:

```bash
make demo
```

Lệnh khởi tạo PostgreSQL và MinIO tạm với cổng ngẫu nhiên trên localhost, nạp 3 tin giả qua loader hiện có, chạy dbt và đối chiếu 3 tin cùng 6 dòng kỹ năng. Kết quả chỉ dùng để học, không phải dữ liệu thị trường. Container tạm được xóa sau khi chạy; không xóa các volume hay thay đổi dữ liệu pipeline hằng ngày. Lần đầu có thể lâu hơn do tải thư viện/image; demo này không mở Metabase. Muốn xem dashboard thật, xem mục Dashboard Metabase bên dưới.

## Quickstart dữ liệu thật

Yêu cầu: Docker Desktop đang chạy, Python 3.12 (`/opt/homebrew/bin/python3.12`).

```bash
make up        # start Postgres + MinIO, create .env
make install   # create .venv and install dependencies
make test      # run pytest

# một phát chạy hết: tạo bucket -> crawl -> load -> dbt build
make ingest PAGES=20
```

`make ingest` chạy tuần tự `bucket → scrape → load → dbt-build` và dùng **một `RUN_ID` chung** cho cả
bốn bước, nên mọi dòng log của một lần chạy đều lọc được bằng `jq`:

```bash
make ingest 2>&1 | jq -c 'select(.level != "debug")'
```

Chạy từng bước (khi cần debug):

```bash
make scrape PAGES=20   # crawl vào raw zone (20 trang ~ 400 tin, ~6 phút)
make load ALL=1        # load mọi partition raw JSONL vào Postgres
make dbt-build         # transform + test
make dbt-freshness     # kiểm tra độ mới của nguồn
make dbt-docs          # tạo và mở tài liệu dbt

# áp lại bộ lọc IT lên dữ liệu đã crawl (không gọi mạng)
.venv/bin/python -m ingestion.reclassify --date 2026-11-26
```

Kiểm tra:

```bash
make psql                   # psql shell -> \dn  (thấy schema raw, analytics)
open http://localhost:9001  # MinIO console (minioadmin / minioadmin)
```

> Postgres được map ra **port 5433** (5432 hay bị chiếm bởi project khác trên máy).
> Kết nối từ ngoài container: `postgresql://djm:djm_dev_password@localhost:5433/jobmarket`

Tắt:

```bash
make down      # stop, keep data
make clean     # stop + delete volumes (destructive)
```

## Tự động hoá miễn phí (launchd)

Pipeline chạy mỗi sáng 7h bằng `launchd` của macOS — không cần server, không tốn phí.

```bash
# cài (một lần)
cp scripts/com.tri121212.djm-daily.plist ~/Library/LaunchAgents/
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.tri121212.djm-daily.plist

# chạy thử ngay
launchctl kickstart -k gui/$(id -u)/com.tri121212.djm-daily
tail -f logs/pipeline-$(date +%Y-%m-%d).log

# gỡ
launchctl bootout gui/$(id -u)/com.tri121212.djm-daily
```

Script `scripts/daily_pipeline.sh` tự bật Docker, crawl, load, kiểm tra freshness, chạy dbt và kiểm tra chất lượng. Lỗi có thể gửi Gmail theo cấu hình `.env.airflow`; xem [báo cáo ngày 17](docs/day-17-report.md). Log ghi vào `logs/`.

| Tài nguyên | Một ngày | Một tháng |
|---|---|---|
| Dữ liệu ghi (MinIO) | ~3 MB | ~90 MB |
| Băng thông tải | ~300 MB | ~9 GB |
| Chi phí | 0đ | 0đ (máy bạn đang bật) |

Lưu ý:
- `launchd` chỉ chạy khi máy thức. Nếu 7h máy ngủ, job sẽ chạy bù ngay khi mở máy.
- **Đặt dự án ngoài `~/Documents`**: macOS TCC chặn tiến trình do `launchd` khởi chạy truy cập Documents/Desktop/Downloads (lỗi `exit 126`). Vì vậy repo nằm ở `~/Projects/`.
- **Không `mv` một project đã tạo venv**: shebang trong `.venv/bin/*` là đường dẫn tuyệt đối. Sau khi đổi chỗ phải `rm -rf .venv && python3.12 -m venv .venv` rồi cài lại.
- **Đồng hồ VM Docker lệch sau khi wake**: máy ngủ sâu rồi tỉnh (đúng lúc 7h), đồng hồ trong VM Linux của Docker có thể chậm hơn macOS vài phút; MinIO sẽ trả `RequestTimeTooSkewed` cho mọi request. `daily_pipeline.sh` đo độ lệch host↔container trước khi crawl, chờ tối đa ~10 phút cho VM tự đồng bộ, chỉ restart Docker Desktop nếu vẫn lệch, và abort kèm log nếu không sửa được.

## Cấu trúc repo

```
.
├── docker-compose.yml      # postgres + minio + minio-init
├── Makefile                # up / install / test / lint / psql
├── docker/init/            # SQL chạy lần đầu khi Postgres khởi tạo
├── ingestion/              # config, log, storage, filter, scraper, reclassify
├── dags/                   # Airflow DAG chạy thủ công
├── dbt/                    # staging, dimensions, facts, marts và tests
├── bin/                    # helper: docker credential bypass
├── docs/                   # source notes, screenshots, ERD
└── .github/workflows/      # CI
```

## Quyết định thiết kế

- **raw là JSONB, không phải bảng cột**: giữ nguyên payload gốc để có thể re-parse khi parser thay đổi; mọi việc làm sạch nằm ở dbt staging.
- **Khoá tự nhiên = id số cuối URL job**; sha256(url) chỉ là fallback. Loader idempotent bằng `ON CONFLICT`.
- **MinIO thay vì ghi file local**: mô phỏng S3 thật, cùng code chạy được trên cloud sau này.
- **Schema `raw` tách khỏi `analytics`**: phân quyền đọc/ghi rõ ràng, dbt không bao giờ ghi vào raw.
- **Chuẩn hoá ở dbt, không ở loader**: alias skill nằm trong seed `skill_aliases.csv` (`js`/`JavaScript`,
  `postgres`/`PostgreSQL`) và `location`/`level` được suy ra bằng SQL. Loader giữ payload gốc, nên đổi
  quy tắc chỉ cần `dbt build` lại — nhưng payload đã crawl **trước** khi sửa parser thì vẫn mang giá trị cũ.
- **`level` suy ra từ title** vì TopDev không có field này; lấy mức cao nhất được nhắc
  (`"(Middle, Senior) Backend"` → `Senior`), không suy ra được thì để `Unknown` thay vì đoán.
- **Log JSON một dòng, có `run_id`**: pipeline chạy không người trông, log là thứ duy nhất để điều tra buổi sáng; mỗi event là một object JSON nên `jq` lọc được theo `run_id`/`event` thay vì đọc text.

## Ghi chú môi trường

- Docker Desktop phải đang chạy (`open -a Docker`).
- Trong phiên sandbox của DSH, Keychain không truy cập được → `make` đã tự trỏ `DOCKER_CONFIG` sang helper `bin/docker-credential-null` để pull image public. Chỉ dùng cho registry public.
- Lộ trình 24 ngày: xem `docs/roadmap-24-days.md`.
- Bàn giao & tiến độ: [docs/HANDOVER.md](docs/HANDOVER.md) · [STATUS.md](STATUS.md) · [AGENTS.md](AGENTS.md).

## Dashboard Metabase

Chạy PostgreSQL và build dbt trước, sau đó chạy `make metabase-up` và mở [Metabase trên máy](http://localhost:3000). Dashboard hiện tại lưu trong volume PostgreSQL riêng của Metabase; dữ liệu lấy qua tài khoản chỉ đọc các bảng phân tích. Xem [báo cáo ngày 16](docs/day-16-report.md) để biết cách đăng nhập và giới hạn.

![Dashboard Metabase với ba biểu đồ kỹ năng, lương và công ty](docs/metabase-dashboard.png)

Ảnh chụp minh họa dữ liệu tại thời điểm chụp; số liệu dashboard thay đổi theo các lượt cập nhật.

Dữ liệu chỉ từ TopDev và lượt quét 40 trang đầu mỗi ngày, không đại diện toàn bộ thị trường. Lương dựa trên các tin công bố lương và `first_seen_dt` là ngày hệ thống thấy tin, không phải ngày đăng. Các lượt chạy phụ thuộc máy Mac và Docker; xem chi tiết giới hạn trong [bàn giao](docs/HANDOVER.md).
