# STATUS — tiến độ dự án

> Cập nhật lần cuối: **2026-12-01** · Người cập nhật: agent + chủ dự án
> Hồ sơ kỹ thuật đầy đủ: [docs/HANDOVER.md](docs/HANDOVER.md) · Luật làm việc: [AGENTS.md](AGENTS.md)
> Cách dùng: cuối mỗi ngày làm việc, sửa đúng các ô ở đây thay vì để README trôi.

## 1. Tổng quan

| Chỉ số | Giá trị |
|---|---|
| Roadmap | **9 / 24 ngày** (~37%), bắt đầu 2026-11-24 |
| Commit | 17 trên `main`, làm việc tuyến tính, không nhánh |
| Test | **66 pytest** + **21 node dbt** (1 seed, 2 model, 18 test) |
| CI | GitHub Actions, 2 job, run #1 SUCCESS 1m02s, badge *passing* |
| Tự động hoá | `launchd` 7:00 sáng, `runs=5`, `last exit code=0` |
| Dữ liệu | 77 posting (raw = staging), 275 dòng skill, 117 skill phân biệt |
| Output phân tích | **chưa có** (chưa có dims/facts/marts) |

## 2. Tiến độ theo ngày

Ký hiệu: ✅ xong · 🟡 một phần · ⬜ chưa làm

| Ngày | Nội dung | Trạng thái | Bằng chứng / ghi chú |
|---|---|---|---|
| 1 | Khung repo + docker-compose + Makefile + pre-commit | ✅ | `e479f6a`, `c792147` |
| 2 | Khảo sát nguồn dữ liệu | ✅ | Đổi ITviec/TopCV → TopDev (403 Cloudflare); `docs/source-notes.md`, `docs/samples/` |
| 3 | Crawler có lịch sự + filter + resume | ✅ | `4ed41ea`, `068a586` |
| 4 | Loader MinIO → Postgres (upsert idempotent) | ✅ | `4e87ce6`; chạy lại: `inserted=0` |
| 5 | Chuẩn hoá salary/skill + unit test | ✅ | 10 case salary, seed alias 60 dòng — `303d280` |
| 6 | Logging JSON + config env + README | ✅ | `310f1fa`; thiếu `docs/day-06-report.md` |
| 7 | dbt init + `stg_job_postings` | ✅ | `1dcc252` |
| 8 | Staging hoàn chỉnh (location/level/alias) | ✅ | `303d280`; `location`, `level`, `unique_combination` |
| 9 | Dimensions (`dim_company/skill/location/date`) | ⬜ **kế tiếp** | `dbt_utils` đã cài (`packages.yml`) |
| 10 | Facts (`fct_job_postings`, `fct_job_skills`) | ⬜ | — |
| 11 | Marts + 1 model incremental | ⬜ | — |
| 12 | dbt docs + lineage + ảnh | ⬜ | `make dbt-docs` đang hỏng |
| 13 | Airflow trong compose + DAG đầu tiên | ⬜ | `dags/` trống |
| 14 | Incremental & backfill theo `{{ ds }}` | ⬜ | — |
| 15 | Schedule, retry, alert | ⬜ | — |
| 16 | Dashboard Metabase + ảnh | ⬜ | — |
| 17 | Data quality + freshness cảnh báo thật | ⬜ | freshness đã cấu hình nhưng chưa ai chạy |
| 18 | README hoàn chỉnh + `make demo` | ⬜ | — |
| 19–22 | Kafka → Spark → dashboard streaming | ⬜ | project thứ 2, chưa tạo repo |
| 23 | CI GitHub Actions | 🟡 xong sớm | `ca11a78`; còn thiếu coverage gate/paths filter |
| 24 | Portfolio, video demo, bullet CV | ⬜ | — |

## 3. Việc ngoài roadmap đã làm (giá trị cao)

- `launchd` chạy 7:00 hằng ngày, $0/tháng — `0008d7c`, `9ccd1ba`
- Clock guard cho Docker VM sau khi máy wake (`RequestTimeTooSkewed`) — `dce820f`
- Log JSON 1 dòng + `run_id` xuyên stage, `make ingest` một phát — `310f1fa`
- `ingestion/reclassify.py`: áp lại filter không cần crawl — `4ed41ea`
- CI 2 job trên Postgres thật + fixture payload — `ca11a78`

## 4. Chặn đường (phải giải quyết trước ngày 9)

| # | Vấn đề | Ảnh hưởng | Trạng thái |
|---|---|---|---|
| 1 | `dt` bị ghi đè khi upsert (`load.py`) | time-series sai; 32 dòng đã bị dời ngày | ⬜ chờ chốt cách sửa |
| 2 | Page đánh dấu done dù còn URL lỗi | mất dữ liệu im lặng | ⬜ |
| 3 | Volume 77 dòng, chỉ crawl 40/480 trang/ngày | mart vô nghĩa | ⬜ chờ chốt backfill |
| 4 | `dbt source freshness` không được chạy ở đâu | cảnh báo chết | ⬜ |

## 5. Quyết định đang chờ chủ dự án

| # | Câu hỏi | Đề xuất của agent |
|---|---|---|
| A | Xử lý `dt` thế nào? | Thêm `first_seen_dt`; mọi mart time-series dùng `first_seen_dt` |
| B | Có backfill toàn bộ 480 trang (~2,5–3h, ~145 job IT)? | Có — chạy một lần rồi quay lại incremental 40 trang/ngày |
| C | `structlog` (đang chỉ được smoke test import) | Bỏ dependency, giữ `ingestion/log.py` |

## 6. Nhật ký cập nhật

- **2026-12-01 (sáng)**: sửa clock-skew guard; logging JSON; đóng ngày 5 & 8; CI xanh.
- **2026-12-01 (chiều)**: audit bàn giao, tạo `AGENTS.md`, `STATUS.md`, `docs/HANDOVER.md`.
