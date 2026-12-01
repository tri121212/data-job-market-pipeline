# Data Job Market Pipeline

End-to-end ELT pipeline for the Vietnamese IT job market: scrape → raw object storage → Postgres → dbt star schema → dashboard, orchestrated by Airflow.

> Status: **Day 1 — infrastructure skeleton**. Ingestion, dbt models and DAGs land in the following days.

## Kiến trúc (mục tiêu)

```mermaid
flowchart LR
    A[TopDev sitemap] -->|scrape JSON-LD| B[MinIO raw/]
    B -->|loader| C[(Postgres raw)]
    C -->|dbt staging| D[(staging)]
    D -->|dbt marts| E[(marts)]
    E --> F[Metabase]
    G[Airflow] -.->|orchestrate| A
    G -.-> B
    G -.-> D
    G -.-> F
```

> Nguồn dữ liệu: **TopDev** — ITviec và TopCV đều chặn bot bằng Cloudflare (403).
> Chi tiết khảo sát và field mapping: [docs/source-notes.md](docs/source-notes.md).

## Tech stack

| Layer | Tool |
|---|---|
| Ingestion | Python 3.12, requests / BeautifulSoup |
| Storage | MinIO (S3-compatible) |
| Warehouse | PostgreSQL 16 |
| Transformation | dbt (postgres adapter) |
| Orchestration | Apache Airflow |
| BI | Metabase |
| Quality | dbt tests + Great Expectations |
| CI | GitHub Actions |

## Quickstart

Yêu cầu: Docker Desktop đang chạy, Python 3.12 (`/opt/homebrew/bin/python3.12`).

```bash
make up        # start Postgres + MinIO, create .env
make install   # create .venv and install dependencies
make bucket    # create the "raw" bucket in MinIO
make test      # run pytest

# crawl jobs into the raw zone (20 pages ~ 400 postings, ~6 min)
make scrape PAGES=20
# load raw JSONL into Postgres
make load ALL=1
# transform + test with dbt
make dbt-build

# re-apply the IT filter to already-crawled data (no network)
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

Script `scripts/daily_pipeline.sh` tự bật Docker, crawl, load, rồi `dbt build`; log ghi vào `logs/`.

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
├── ingestion/              # config, storage, filter, scraper, reclassify
├── dags/                   # Airflow DAGs
├── dbt/                    # dbt project (staging models, tests, sources)
├── quality/                # Great Expectations suites
├── bin/                    # helper: docker credential bypass
├── docs/                   # source notes, screenshots, ERD
└── .github/workflows/      # CI
```

## Quyết định thiết kế

- **raw là JSONB, không phải bảng cột**: giữ nguyên payload gốc để có thể re-parse khi parser thay đổi; mọi việc làm sạch nằm ở dbt staging.
- **Khoá tự nhiên = sha256(url)**: URL job ổn định, chống trùng khi scrape lại; loader idempotent bằng `ON CONFLICT`.
- **MinIO thay vì ghi file local**: mô phỏng S3 thật, cùng code chạy được trên cloud sau này.
- **Schema `raw` tách khỏi `analytics`**: phân quyền đọc/ghi rõ ràng, dbt không bao giờ ghi vào raw.

## Ghi chú môi trường

- Docker Desktop phải đang chạy (`open -a Docker`).
- Trong phiên sandbox của DSH, Keychain không truy cập được → `make` đã tự trỏ `DOCKER_CONFIG` sang helper `bin/docker-credential-null` để pull image public. Chỉ dùng cho registry public.
- Lộ trình 24 ngày: xem `docs/roadmap-24-days.md`.
