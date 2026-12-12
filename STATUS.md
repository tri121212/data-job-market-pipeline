# STATUS — tiến độ & quyết định

> Cập nhật: **2026-12-05** · Hồ sơ kỹ thuật: [docs/HANDOVER.md](docs/HANDOVER.md) · Luật làm việc: [AGENTS.md](AGENTS.md)
> Cập nhật file này vào cuối mỗi ngày làm việc — đừng ghi tiến độ vào README.

## 1. Tổng quan

| Chỉ số | Giá trị |
|---|---|
| Roadmap | **21 / 24 ngày** (88%) · khởi động 2026-11-24 |
| Git | `main` tuyến tính, không nhánh; 1 commit/việc |
| Test | 81 pytest (gồm 3 test Postgres cô lập khi cấu hình DSN) + 69 node dbt (1 seed, 12 model, 56 test) |
| CI | lint/pytest, dbt và kiểm thử phép tính Spark |
| Tự động hoá | launchd 7:00, `runs=5`, `last exit code=0` |
| Output phân tích | đã có dimensions, facts và marts phân tích |

## 2. Bảng 24 ngày

✅ xong · 🟡 một phần · ⬜ chưa

| Ngày | Nội dung | Trạng thái |
|---|---|---|
| 1 | Khung repo, docker-compose, Makefile, pre-commit | ✅ |
| 2 | Khảo sát nguồn dữ liệu (→ TopDev) | ✅ |
| 3 | Crawler + filter + resume | ✅ |
| 4 | Loader upsert idempotent | ✅ |
| 5 | Chuẩn hoá salary/skill + unit test | ✅ |
| 6 | Logging JSON + config env + README | ✅ |
| 7 | dbt init + `stg_job_postings` | ✅ |
| 8 | Staging hoàn chỉnh (location/level/alias) | ✅ |
| 9 | Dimensions (`dim_company/skill/location/date`) | ✅ |
| 10 | Facts (`fct_job_postings`, `fct_job_skills`) | ✅ |
| 11 | Marts + 1 model incremental | ✅ |
| 12 | dbt docs + lineage | ✅ |
| 13 | Airflow trong compose + DAG đầu tiên | ✅ chạy thủ công thành công |
| 14 | Incremental & backfill theo `{{ ds }}` | ✅ replay thủ công 7 ngày trên fixture cô lập |
| 15 | Schedule, retry, alert | 🟡 retry và email thật đã kiểm chứng; SLA thử scheduler cô lập thành công; lịch 23:00 vẫn tắt, khóa chung chưa tích hợp |
| 16 | Metabase dashboard + ảnh | ✅ dashboard và ảnh đã lưu; khôi phục và đối chiếu PostgreSQL thành công |
| 17 | Data quality + freshness cảnh báo thật | ✅ kiểm thử chất lượng cô lập, xác nhận nhận email thử và pipeline gọi SMTP khi lỗi giả lập |
| 18 | README final + `make demo` | ✅ demo cô lập chạy trên bản sao mới, đối chiếu 3 tin và 6 dòng kỹ năng |
| 19 | Kafka + producer/consumer streaming (project 2) | ✅ thử 15 sự kiện thật qua Kafka |
| 20 | Spark Structured Streaming + Parquet | ✅ thử Kafka → Spark → MinIO và restart checkpoint cô lập |
| 21 | Dữ liệu trễ/trùng và replay | ✅ thử Kafka → Spark → PostgreSQL cô lập |
| 22 | Dashboard streaming | ✅ Streamlit, PostgreSQL thử, biểu đồ và GIF |
| 23 | CI GitHub Actions | 🟡 xong sớm |
| 24 | Portfolio, video demo, bullet CV | ⬜ |

**Ngoài roadmap đã làm:** launchd 7h ($0/tháng) · clock guard cho Docker VM · log JSON + `run_id` ·
`reclassify` · `make ingest` · CI 2 job trên Postgres thật.

## 3. Chặn đường (giải quyết trước ngày 9)

| # | Vấn đề | Trạng thái |
|---|---|---|
| 1 | `dt` bị ghi đè khi upsert → time-series sai | ✅ đã đối chiếu 104/104 với MinIO |
| 2 | Page done dù còn URL lỗi → mất dữ liệu im lặng | 🟡 đã retry URL và phân biệt sitemap rỗng; state cũ còn 283 failed_pages, cần chạy lại partition để xác nhận |
| 3 | Volume 77 dòng, chỉ crawl 40/480 trang/ngày | 🟡 đã kiểm tra 480 trang: 197 có URL, 283 XML rỗng; DB 107 job ngày 03/12 |
| 4 | `dbt source freshness` không chạy ở đâu | ✅ lượt launchd 03/12 freshness PASS |

Bằng chứng chi tiết: [docs/HANDOVER.md](docs/HANDOVER.md) mục 3 (dữ liệu) và mục 11 (nợ kỹ thuật).

## 4. Quyết định của chủ dự án

| | Câu hỏi | Đề xuất |
|---|---|---|
| A | Xử lý `dt` thế nào? | Thêm `first_seen_dt`; mọi mart time-series dùng nó |
| B | Backfill 480 trang một lần (~2,5–3h, ~145 job IT)? | Có, rồi quay lại incremental 40 trang/ngày |
| C | `structlog` (chỉ smoke test import) | Bỏ, giữ `ingestion/log.py` |

**Đã chốt:** A thêm `first_seen_dt`; B backfill 480 trang sau khi sửa retry; C bỏ `structlog` sau khi kiểm tra code.

## 5. Nhật ký

- **2026-12-12** — ngày 22: dashboard Streamlit đọc PostgreSQL streaming, kiểm tra tự làm mới với dữ liệu giả; xem [báo cáo](docs/day-22-report.md).

- **2026-12-12** — lượt 7h lỗi lệch giờ MinIO và SMTP DNS; chạy lại thành công 40 trang, nạp 7 tin mới, DB 126 tin. Tăng độ tin cậy phép đo giờ và thử kết nối SMTP khi DNS gián đoạn; chưa chứng minh nguyên nhân sâu lỗi lệch giờ hay gửi email thật. Xem [báo cáo](docs/pipeline-recovery-2026-12-12.md).

- **2026-12-11** — lượt 10/12 lỗi kết nối cả 40 sitemap; trước 7h ngày 11/12 nguồn đã phản hồi khi kiểm tra. Crawler được bổ sung dừng sau ba lỗi kết nối sitemap liên tiếp, lưu trạng thái để chạy lại. Chưa có kết quả lịch 7h ngày 11/12. Xem [báo cáo](docs/pipeline-recovery-2026-12-11.md).

- **2026-12-09** — lượt 7h thất bại vì MinIO báo lệch giờ; lượt chạy lại bị dừng sau ba trang TopDev lỗi HTTPS. Chưa hoàn tất nạp dữ liệu ngày 09/12. Bộ kiểm tra đồng hồ được tăng cường, chưa chứng minh nguyên nhân lệch giờ buổi sáng. Chi tiết: [báo cáo xử lý sự cố](docs/pipeline-recovery-2026-12-09.md).

- **2026-12-01 sáng** — sửa clock-skew guard · logging JSON · đóng ngày 5 & 8 · CI xanh.
- **2026-12-01 chiều** — audit bàn giao · tạo `AGENTS.md`, `STATUS.md`, `docs/HANDOVER.md`.
- **2026-12-01** — Phase 0: sửa dbt docs, nối freshness vào Makefile/CI, sửa README và dọn `.gitkeep` thừa.
- **2026-12-01 tối** — tóm gọn 3 tài liệu, bỏ trùng lặp, mỗi file một vai trò.

- **2026-12-01 khuya** — Phase 1: thêm `first_seen_dt`, test loader PostgreSQL, retry URL lỗi, bỏ `structlog`; backfill đang chạy. Xem [báo cáo Phase 1](docs/phase-01-report.md).

- **2026-12-02** — kiểm tra 480 sitemap; 283 XML rỗng xác nhận lần hai, retry URL trang 124 thành công; DB 104 job, dbt PASS=22. Chi tiết và giới hạn: [báo cáo Phase 1](docs/phase-01-report.md).

- **2026-12-02** — kiểm tra XML sitemap, nhận diện sitemap rỗng hợp lệ và nối freshness vào daily script; state lịch sử chưa thay đổi. Chi tiết: [báo cáo ổn định pipeline](docs/pipeline-stability-report.md).

- **2026-12-02** — ngày 9: 4 dimension, kiểm tra khóa và đối chiếu staging; xem [báo cáo ngày 9](docs/day-09-report.md).

- **2026-12-02** — ngày 10: hai facts, kiểm thử grain và relationships; DB đối chiếu 104 posting và 337 job–skill. Xem [báo cáo ngày 10](docs/day-10-report.md).

- **2026-12-02** — ngày 11: ba marts phân tích và một model incremental; chạy lại và đối chiếu với facts. Xem [báo cáo ngày 11](docs/day-11-report.md).

- **2026-12-02** — ngày 12: mô tả dbt models/cột chính, tạo catalog và kiểm tra lineage; xem [báo cáo ngày 12](docs/day-12-report.md).

- **2026-12-02** — ngày 13: Airflow profile riêng, DAG thủ công chạy thành công; scrape không crawl lại trang đã xong, loader upsert 77 dòng và dbt PASS=69. Xem [báo cáo ngày 13](docs/day-13-report.md).

- **2026-12-03** — ngày 14: replay thủ công theo `ds`, bảo vệ payload mới nhất, thử 7 partition cô lập và retry. Có sự cố scheduler nhận lượt thử đầu, 77 dòng thật đổi `last_seen_at`; đối chiếu 107/107 payload/ngày với MinIO khớp. Xem [báo cáo ngày 14](docs/day-14-report.md).

- **2026-12-03** — ngày 15: chuẩn bị lịch Airflow tắt mặc định và retry; cảnh báo đang chờ chọn kênh. Xem [báo cáo ngày 15](docs/day-15-report.md).

- **2026-12-03** — ngày 15: chọn Gmail, kiểm chứng ba lần retry và chủ dự án xác nhận đã nhận cảnh báo lỗi thật; SLA 1 giờ đã cấu hình nhưng chưa xác nhận gửi khi quá hạn. Xem [báo cáo ngày 15](docs/day-15-report.md).

- **2026-12-03** — ngày 15: thử SLA với scheduler, PostgreSQL và SMTP giả cô lập: 2 SLA miss, 2 thông báo và 2 thư; thử khóa PostgreSQL giữa host và container. Khóa chưa được nối vào pipeline thật. Xem [báo cáo ngày 15](docs/day-15-report.md).

- **2026-12-03** — ngày 16: Metabase cục bộ và ba biểu đồ đã truy vấn DB thành công; tài khoản chỉ đọc marts, chờ xác nhận giao diện và ảnh. Xem [báo cáo ngày 16](docs/day-16-report.md).

- **2026-12-04** — ngày 16: kiểm tra giao diện, lưu định nghĩa dashboard và test vào repo; còn thử khôi phục trên Metabase mới và lưu ảnh.

- **2026-12-04** — ngày 16: khôi phục dashboard trong Metabase tạm thành công, ba truy vấn khớp PostgreSQL; còn lưu ảnh.

- **2026-12-04** — ngày 16 hoàn tất: lưu ảnh dashboard vào README và báo cáo; đã kiểm chứng khôi phục, truy vấn và quyền đọc.

- **2026-12-04** — ngày 17: kiểm tra chất lượng cho launchd, thử lỗi bằng PostgreSQL cô lập và email thử SMTP; đang chờ chủ dự án xác nhận nhận thư. Xem [báo cáo ngày 17](docs/day-17-report.md).

- **2026-12-04** — ngày 17: chủ dự án xác nhận nhận email thử; pipeline cô lập giả lập lỗi chất lượng, thoát mã 1 và gọi SMTP gửi email thử thành công. Xem [báo cáo ngày 17](docs/day-17-report.md).

- **2026-12-04** — ngày 18: cập nhật README, thêm demo PostgreSQL/MinIO cô lập; thử bản sao không có venv mất 29 giây với cache sẵn. Xem [báo cáo ngày 18](docs/day-18-report.md).

- **2026-12-05** — ngày 19: Kafka KRaft, producer WebSocket dữ liệu công khai và consumer CLI; thử 15 sự kiện qua Kafka. Xem [báo cáo ngày 19](docs/day-19-report.md).

- **2026-12-05** — ngày 20: Spark tổng hợp theo phút, lưu Parquet và checkpoint MinIO riêng; đối chiếu dữ liệu giả và thử restart. Xem [báo cáo ngày 20](docs/day-20-report.md).

- **2026-12-05** — ngày 21: thử sự kiện trễ, trùng, rollback và restart với Kafka/Spark/PostgreSQL cô lập. Xem [báo cáo ngày 21](docs/day-21-report.md).
