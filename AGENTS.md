# AGENTS.md — luật dự án cho coding agent

Đọc file này **trước khi sửa bất kỳ file nào**. Hồ sơ đầy đủ: [docs/HANDOVER.md](docs/HANDOVER.md).
Tiến độ từng ngày: [STATUS.md](STATUS.md).

## 1. Dự án là gì

ELT pipeline cho thị trường IT Việt Nam: crawl TopDev → MinIO → Postgres (raw JSONB) → dbt staging
→ (sắp tới) dims/facts/marts → dashboard. Chạy thật hằng ngày bằng `launchd` lúc 7:00 sáng.

**Không xây lại từ đầu.** Mọi thay đổi phải tiến hoá trên nền hiện có, giữ lịch sử git tuyến tính.

## 2. Bất biến (vi phạm là sai, kể cả khi test xanh)

- **`raw` là nguồn sự thật**: `raw.job_postings` chỉ ghi qua `ingestion/load.py` (upsert), không UPDATE
  tay, không xoá. Mọi làm sạch/chuẩn hoá nằm ở dbt.
- **Khoá tự nhiên** = id số cuối URL job (`explore.job_id_from_url`), sha256 chỉ là fallback.
  `identifier.value` của JSON-LD là **company id**, không phải job id.
- **Idempotent theo `dt`**: chạy lại cùng ngày phải ghi đè, không nhân đôi; loader dùng `ON CONFLICT`.
- **Web là nguồn bên ngoài**: lịch sự (1 req/s, retry backoff, User-Agent rõ ràng), không vượt Cloudflare.
- **`.env` và `logs/` không bao giờ commit**; không thêm secret vào code, compose hay CI.
- **Không sửa tay** `_state/`, `_rejects/`, hay nội dung MinIO để "chữa cháy" — dùng code.

## 3. Ngôn ngữ & commit

- Tài liệu, README, `docs/*.md`: **tiếng Việt**. Comment trong code, docstring, log event, tên biến:
  **tiếng Anh** (nhất quán với code hiện tại).
- Commit theo Conventional Commits, subject tiếng Anh, ≤ 72 ký tự:
  `feat(scope): ...` · `fix(scope): ...` · `docs: ...` · `ci: ...` · `chore: ...`.
- Commit nhỏ, mỗi commit chạy được. Nhánh: `feat/…`, `fix/…` cho thay đổi ≥3 file; việc nhỏ commit
  thẳng `main`.

## 4. Lệnh chuẩn

```bash
make up            # docker: postgres 5433 + minio 9000/9001
make test          # pytest (66 test)
make lint          # ruff check  (CI còn chạy ruff format --check)
make dbt-build     # dbt build -> 1 seed + 2 model + 18 test
make ingest PAGES=20   # bucket -> scrape -> load -> dbt, 1 RUN_ID chung
make psql          # psql trong container (schema: raw, analytics, analytics_staging)
```

Trước khi commit: `make test && make lint && make dbt-build` phải xanh.
`make dbt-docs` hiện **hỏng** (`cd dbt` hai lần) — nếu sửa được thì sửa, đừng bỏ qua như tính năng.

## 5. Kiểm chứng thay vì phỏng đoán

- Muốn biết pipeline đúng/sai: chạy thật (`make ingest`, `dbt build`) và **đọc số liệu trong DB**,
  không suy ra từ việc "code trông đúng".
- Thay đổi ảnh hưởng dữ liệu (parse, filter, chuẩn hoá) phải kèm test dùng dữ liệu thật trong
  `docs/samples/` hoặc `tests/fixtures/`.
- CI có thể xanh mà dữ liệu vẫn sai (dbt chạy trên fixture) → kiểm tra local trước khi push.

## 6. Môi trường (macOS, máy này)

- Python 3.12 tại `/opt/homebrew/bin/python3.12`; venv `.venv` (đừng `mv` project: shebang là đường dẫn tuyệt đối).
- Repo **phải** nằm ngoài `~/Documents|Desktop|Downloads` (TCC chặn launchd → `exit 126`).
- Docker Desktop phải chạy. Sau khi máy ngủ sâu, đồng hồ VM Docker có thể lệch → MinIO trả
  `RequestTimeTooSkewed`; `scripts/daily_pipeline.sh` đã có clock guard, đừng xoá.
- Một số biến môi trường là workaround của harness cũ (`DOCKER_CONFIG`, `PRE_COMMIT_HOME`) — giữ
  nguyên trừ khi có lý do rõ ràng và đã kiểm chứng.

## 7. Nơi viết tài liệu

| Loại | Nơi |
|---|---|
| Báo cáo ngày | `docs/day-NN-report.md` (theo mẫu day-03/04/05) |
| Tiến độ roadmap | `STATUS.md` (cập nhật cuối mỗi ngày làm việc) |
| Quyết định thiết kế | README mục "Quyết định thiết kế" hoặc `docs/HANDOVER.md` mục 7 |
| Ghi chú nguồn dữ liệu | `docs/source-notes.md` |
| Hỏi đáp ôn tập | `docs/study-notes-qa.md` |

## 8. Định nghĩa "xong" cho một thay đổi

1. `make test`, `make lint`, `make dbt-build` xanh (hoặc lý do rõ ràng nếu không chạy được).
2. Có test cho hành vi mới (hoặc giải thích vì sao không cần).
3. `STATUS.md` và tài liệu liên quan được cập nhật, không để lệch như README hiện tại.
4. Commit conventional, đẩy lên `origin/main`, CI xanh.
