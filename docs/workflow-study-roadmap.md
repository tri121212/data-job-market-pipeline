# Workflow và roadmap học dự án Data Job Market Pipeline

> Ảnh chụp ngày 02/12/2026. Đây là tài liệu học riêng; trạng thái vận hành và số liệu có thể thay đổi. Khi cần thông tin mới nhất, đối chiếu [STATUS.md](../STATUS.md) và [HANDOVER.md](HANDOVER.md).

## 1. Dự án giải quyết bài toán gì?

Mục tiêu là thu thập tin tuyển dụng IT tại Việt Nam và chuẩn bị dữ liệu để sau này trả lời: kỹ năng nào xuất hiện nhiều, mức lương thay đổi theo vị trí/kỹ năng thế nào, công ty nào tuyển nhiều. Dự án hiện đã thu thập và chuẩn hóa bước đầu; **đã có marts phân tích và dashboard Metabase cục bộ**; kết quả phản ánh dữ liệu thu thập được, chưa đại diện toàn thị trường.

## 2. Workflow đang chạy

```text
07:00 launchd trên macOS
  → scripts/daily_pipeline.sh: chuẩn bị dịch vụ, kiểm tra đồng hồ
  → TopDev sitemap → chọn URL → tải trang → đọc JSON-LD → lọc job IT
  → MinIO: lưu JSONL, HTML, lý do loại và trạng thái chạy
  → ingestion/load.py: UPSERT vào PostgreSQL raw.job_postings
  → dbt: seed skill_aliases → stg_job_postings + stg_job_skills → kiểm thử
  → logs/: tra kết quả và run_id

Hiện tại: staging → dimensions → facts → marts
Hiện tại: marts → dashboard Metabase cục bộ
```

Một job ví dụ: hệ thống lấy ID số cuối URL làm `source_id`, giữ dữ liệu gốc trong `payload` JSONB, sau đó dbt tạo thông tin đã chuẩn hóa và tách danh sách skill thành các dòng. SHA-256 chỉ là phương án dự phòng khi không lấy được ID. `raw.job_postings` là nguồn sự thật; chỉ loader ghi vào bảng này.

| Bước | Đã làm | Học ở đâu / câu hỏi nên tự trả lời |
|---|---|---|
| Khởi động | Docker Compose cho PostgreSQL và MinIO; Makefile gom lệnh. | [docker-compose.yml](../docker-compose.yml), [Makefile](../Makefile): container và volume có vai trò gì? |
| Nguồn | Khảo sát nguồn và chọn TopDev; dùng sitemap và JSON-LD. | [source-notes.md](source-notes.md), [explore.py](../ingestion/explore.py): sitemap và JSON-LD giúp lấy dữ liệu thế nào? |
| Lọc và crawl | Lọc URL/title, phân loại job IT, giới hạn tốc độ và retry; lưu URL lỗi để chạy lại. | [filter.py](../ingestion/filter.py), [scrape.py](../ingestion/scrape.py): vì sao cần lưu lý do loại và URL lỗi? |
| Lưu object | Lưu JSONL theo ngày/trang, HTML nén, trạng thái, kết quả loại và tóm tắt trong MinIO. | [storage.py](../ingestion/storage.py), HANDOVER mục 2: object storage khác bảng SQL ra sao? |
| Load raw | UPSERT theo `source_id`; chạy lại không nhân đôi. `first_seen_dt` giữ partition sớm nhất đã quan sát. | [load.py](../ingestion/load.py), [test_load_postgres.py](../tests/test_load_postgres.py): `ON CONFLICT` làm gì? |
| Chuẩn hóa | Hai staging model: một dòng/job và một dòng/(job, skill); seed ánh xạ alias skill. | [stg_job_postings.sql](../dbt/models/staging/stg_job_postings.sql), [stg_job_skills.sql](../dbt/models/staging/stg_job_skills.sql), [skill_aliases.csv](../dbt/seeds/skill_aliases.csv): grain là gì? |
| Chất lượng | pytest, ruff, dbt tests; source freshness có trong Makefile và CI. | [schema.yml](../dbt/models/staging/schema.yml), [tests](../tests): unique, not-null và relationship bắt lỗi nào? |
| Điều phối và quan sát | launchd đặt lịch 7:00; shell script chạy pipeline, xử lý clock skew; log có `run_id`. | [daily_pipeline.sh](../scripts/daily_pipeline.sh), [log.py](../ingestion/log.py): lần theo một `run_id` qua các bước như thế nào? |
| CI | GitHub Actions chạy lint/pytest và dbt trên Postgres 16; test loader tích hợp chạy với database test. | [.github/workflows/ci.yml](../.github/workflows/ci.yml): CI fixture khác dữ liệu thực thế nào? |

**Phân biệt ngày:** `dt` là partition của lần load gần nhất; `first_seen_dt` là partition sớm nhất hệ thống đã quan sát, **không phải ngày đăng tuyển**. Phân tích theo ngày đầu quan sát nên dùng `first_seen_dt`.

## 3. Đã làm đến đâu?

- Ngày 1–8: nền tảng, khảo sát, ingestion, loader và dbt staging đã hoàn thành theo STATUS. CI ngày 23 được làm sớm; launchd chạy trước khi xây Airflow.
- Phase 0: sửa lệnh dbt docs, thêm lệnh/CI freshness, chỉnh README và dọn file thừa.
- Phase 1: sửa ngày đầu quan sát, lưu và retry URL lỗi, thêm test loader trên PostgreSQL, kiểm tra backfill 480 trang. Chi tiết: [phase-01-report.md](phase-01-report.md).
- Ảnh chụp sau backfill ngày 02/12: **104 job**, 337 dòng job–skill, 139 skill phân biệt. Đây là số liệu tại thời điểm kiểm tra, không phải cam kết cập nhật tự động trong tài liệu này.
- Lượt chạy theo lịch 02/12: 40 trang thành công, loader thêm 5 và cập nhật 37 lượt, dbt `PASS=22`; hoàn tất 08:49:31 sau chờ đồng bộ đồng hồ.

## 4. Roadmap phần chưa làm

| Thứ tự | Công việc | Sản phẩm và kiến thức cần học | Trạng thái |
|---|---|---|---|
| Trước ngày 9 | Xử lý nợ vận hành | Code đã phân biệt sitemap rỗng hợp lệ; state cũ vẫn ghi 283 `failed_pages` cho đến khi chạy lại partition. Retry partition cũ còn thủ công; freshness đã thêm vào daily script và chờ kiểm chứng lượt chạy theo lịch. | 🟡 Một phần |
| Ngày 9 | Dimensions | `dim_company`, `dim_skill`, `dim_location`, `dim_date`: bảng mô tả các thực thể; học key và grain. | ✅ Đã làm |
| Ngày 10 | Facts | `fct_job_postings`, `fct_job_skills`: bảng sự kiện và liên kết job–skill; học quan hệ fact–dimension. | ✅ Đã làm |
| Ngày 11 | Marts và incremental | Tạo bảng phục vụ câu hỏi phân tích, ít nhất một model incremental; học cập nhật từng phần và kiểm tra chạy lại. | ✅ Đã làm |
| Ngày 12 | dbt docs và lineage | Mô tả model/cột chính, tạo catalog và kiểm tra quan hệ phụ thuộc. | ✅ Đã làm |
| Ngày 13–15 | Airflow, backfill, lịch/retry/alert | Ngày 13–14 đã có DAG và replay thủ công theo ngày; launchd vẫn chạy 7:00. Ngày 15 có lịch mặc định tắt, retry và email Airflow đã thử Gmail thật; SLA đã thử scheduler cô lập; lịch vẫn tắt, khóa chống chạy chồng chưa tích hợp. | 🟡 Đang làm |
| Ngày 16–18 | Metabase, chất lượng và demo | Ngày 16 hoàn tất dashboard và ảnh; ngày 17 đã kiểm thử chất lượng và cảnh báo Gmail; ngày 18 có README và demo dữ liệu mẫu cô lập. | ✅ Đã làm |
| Ngày 19 | Kafka và producer/consumer | Nhận sự kiện công khai qua WebSocket, gửi và đọc từ Kafka. | ✅ Đã kiểm chứng ngắn |
| Ngày 20 | Spark Structured Streaming | Aggregate theo phút, Parquet và checkpoint; thử dữ liệu giả và restart. | ✅ Đã kiểm chứng cô lập |
| Ngày 21 | Dữ liệu trễ/trùng và replay | Kiểm thử Spark và sink PostgreSQL cô lập; chưa chứng minh exactly-once end-to-end. | ✅ Đã thử cô lập |
| Ngày 22 | Dashboard streaming | Streamlit đọc PostgreSQL streaming, OHLC và volume. | ✅ Đã kiểm tra với dữ liệu giả |
| Ngày 23–24 | CI và portfolio | CI 2 job đã có; hoàn thiện portfolio/video/bullet CV còn lại. | 🟡 CI đã làm sớm |

Roadmap gốc có mục tiêu và bài tập chi tiết hơn: [roadmap-24-days.md](roadmap-24-days.md). Không hiểu các con số ngày là lịch cam kết thực tế.

## 5. Lộ trình tự học đề xuất

1. **Bức tranh tổng thể:** đọc mục 1–3 ở đây, sau đó [HANDOVER](HANDOVER.md) mục 1–4. Tự vẽ lại đường đi của một job từ URL tới staging.
2. **Python ingestion:** đọc `explore.py` → `filter.py` → `scrape.py` → `storage.py`. Theo dõi một URL thành object; giải thích retry, rate limit và resume.
3. **PostgreSQL:** đọc `load.py` và test loader. Giải thích khóa chính, JSONB, UPSERT, idempotency và sự khác nhau giữa `dt` với `first_seen_dt`.
4. **dbt:** đọc `sources.yml`, seed và hai model staging. Tự xác định grain mỗi bảng và lý do test relationship/unique.
5. **Vận hành:** đọc daily script, workflow CI và báo cáo Phase 1. Phân biệt test fixture trong CI với kiểm chứng dữ liệu thật; tìm hiểu clock skew và giới hạn của launchd khi máy tắt.
6. **Thiết kế phân tích:** phác thảo dimensions/facts/marts cho ba câu hỏi ở mục 1; kiểm tra grain và nguồn ngày trước khi viết SQL. Tham khảo [study-notes-qa.md](study-notes-qa.md).

### Bài tập đọc an toàn

Các lệnh sau chỉ xem trạng thái/tài liệu, không chạy crawl hoặc sửa dữ liệu:

```bash
git status --short --branch
cat STATUS.md
rg -n 'first_seen_dt|ON CONFLICT' ingestion/load.py
rg -n 'ref\(|source\(' dbt/models/staging
```

Khi thực hành với môi trường chạy thật, đọc runbook HANDOVER mục 8–9 trước. Không tự sửa bảng `raw`, object state hay log để làm số liệu có vẻ đúng.

## 6. Những điều cần nhớ khi đọc số liệu

- Mẫu phụ thuộc TopDev và bộ lọc IT; 104 job không đại diện đầy đủ thị trường.
- Trong lần kiểm tra 480 trang, 197 có URL và 283 trả XML rỗng khi kiểm tra lại; 283 trang rỗng vẫn nằm trong `failed_pages`.
- `first_seen_dt` là ngày hệ thống quan sát trong partition, không phải ngày công ty đăng tin.
- CI xanh chứng minh các kiểm tra trên môi trường test đi qua, không chứng minh dữ liệu sản xuất đầy đủ hay luôn mới.
- Một số đoạn HANDOVER giữ số liệu/bằng chứng cũ; ưu tiên nhãn ngày và báo cáo Phase 1 khi đối chiếu với ảnh chụp gần hơn.
