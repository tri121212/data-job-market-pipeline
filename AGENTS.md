# AGENTS.md — luật dự án cho coding agent

Đọc trước khi sửa file: file này (luật) → [STATUS.md](STATUS.md) (đang ở đâu, chờ quyết định gì)
→ [docs/HANDOVER.md](docs/HANDOVER.md) (sự thật kỹ thuật). Dự án đang tiến hoá, **không xây lại từ đầu**.

## 1. Bất biến (vi phạm là sai, kể cả khi test xanh)

- **`raw` là nguồn sự thật**: `raw.job_postings` chỉ ghi qua `ingestion/load.py` (upsert). Không UPDATE
  tay, không xoá. Mọi làm sạch/chuẩn hoá thuộc về dbt.
- **Khoá tự nhiên** = id số cuối URL job (`explore.job_id_from_url`); sha256 chỉ là fallback.
  `identifier.value` trong JSON-LD là **company id**, không phải job id.
- **Idempotent theo `dt`**: chạy lại cùng ngày phải ghi đè, không nhân đôi (`ON CONFLICT`).
- **Nguồn web là bên ngoài**: 1 req/s, retry backoff, User-Agent rõ ràng, không vượt Cloudflare.
- **Không commit** `.env`, `logs/`, target/artifact của dbt; không thêm secret vào code/compose/CI.
- **Không sửa tay** `_state/`, `_rejects/` hay nội dung MinIO để chữa cháy — sửa code.

## 2. Ngôn ngữ & commit

- Tài liệu/README/`docs/*.md`: **tiếng Việt**. Comment, docstring, log event, tên biến: **tiếng Anh**.
- Conventional Commits, subject tiếng Anh ≤ 72 ký tự: `feat(scope):` `fix(scope):` `docs:` `ci:` `chore:`.
- Commit nhỏ, mỗi commit chạy được. Thay đổi ≥3 file: nhánh `feat/…` + PR; việc nhỏ: commit thẳng `main`.

## 3. Lệnh & kiểm chứng

```bash
make up                          # postgres 5433 + minio 9000/9001
make test && make lint           # 66 pytest + ruff
make dbt-build                   # 1 seed + 2 model + 18 test
make ingest PAGES=20             # bucket → scrape → load → dbt, 1 RUN_ID
```

- Trước khi commit: `make test && make lint && make dbt-build` phải xanh.
- `make dbt-docs` **đang hỏng** (`cd dbt` hai lần) — sửa được thì sửa, đừng coi là bình thường.
- Kiểm chứng bằng **số liệu trong DB**, không bằng "code trông đúng". CI xanh không chứng minh dữ liệu đúng
  (dbt chạy trên fixture 3 dòng).

## 4. Môi trường (macOS, máy này)

- Python 3.12 `/opt/homebrew/bin/python3.12`; venv `.venv` — **không `mv` project** (shebang tuyệt đối).
- Repo phải ngoài `~/Documents|Desktop|Downloads` (TCC chặn launchd → `exit 126`).
- Docker Desktop phải chạy. Sau khi máy ngủ sâu, đồng hồ VM lệch → MinIO trả `RequestTimeTooSkewed`;
  `scripts/daily_pipeline.sh` có clock guard, đừng xoá.
- Chi tiết biến môi trường, sự cố đã gặp, workaround harness: [docs/HANDOVER.md](docs/HANDOVER.md) mục 7, 9.

## 5. Viết tài liệu ở đâu

| Loại | Nơi |
|---|---|
| Báo cáo ngày | `docs/day-NN-report.md` (mẫu: day-03/04/05) |
| Tiến độ, quyết định | `STATUS.md` |
| Sự thật kỹ thuật, ADR | `docs/HANDOVER.md` |
| Nguồn dữ liệu | `docs/source-notes.md` |
| Q&A ôn tập | `docs/study-notes-qa.md` |

Không ghi tiến độ vào README (đã từng trôi: README ghi "ngày 6" khi đã xong 9 ngày).

## 6. Việc chưa được chốt

Khi gặp các mục ở [STATUS.md](STATUS.md) mục 4 (`first_seen_dt`, backfill 480 trang, `structlog`):
**hỏi chủ dự án trước khi tự quyết** — đây là thay đổi ảnh hưởng dữ liệu/lịch sử.

## 7. Định nghĩa "xong"

1. `make test`, `make lint`, `make dbt-build` xanh (hoặc nêu rõ vì sao không chạy được).
2. Có test cho hành vi mới, hoặc giải thích lý do không cần.
3. `STATUS.md` + tài liệu liên quan đã cập nhật, không để lệch như README hiện tại.
4. Commit conventional, push `origin/main`, CI xanh.
