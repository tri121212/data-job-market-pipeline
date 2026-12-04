# Báo cáo ngày 18 — README và demo

Ngày 04/12/2026: cập nhật README theo kiến trúc thực tế và thêm `make demo`. Demo dùng ba tin giả, hai container PostgreSQL/MinIO tạm với cổng ngẫu nhiên trên localhost; ghi dữ liệu mẫu vào MinIO rồi dùng `ingestion.load` và dbt hiện có. Không crawl thật, không mở Metabase và không sử dụng volume sản xuất.

## Kết quả kiểm chứng

Trên bản sao chưa có `.venv`, Docker image và cache thư viện đã sẵn trên máy:

```text
clean_total_seconds=29
dbt: PASS=69 WARN=0 ERROR=0 SKIP=0 TOTAL=69
demo.raw_postings=3 expected=3
demo.fact_postings=3 expected=3
demo.fact_job_skills=6 expected=6
```

Lần thử đầu phát hiện kiểm tra thư viện dbt nhầm thư mục dự án với thư viện; đã sửa kiểm tra executable và thử lại thành công trên bản sao sạch khác. Sau demo, `raw.job_postings` thật vẫn có 113 tin; không còn container tên `djm-demo-*`. Một test kiểm tra trường hợp container thứ hai khởi động lỗi thì container thứ nhất được dọn.

## Giới hạn

Thời gian trên chưa bao gồm tải lạnh Docker image và các gói chưa có trong cache; mạng chậm có thể vượt 10 phút. Demo cần Docker Desktop, Python 3.12 theo đường dẫn Makefile và mạng để cài phụ thuộc, chạy `dbt deps`; chưa xác minh trên máy của người khác. Container tạm được dọn khi tiến trình kết thúc bình thường hoặc báo lỗi, nhưng nếu tiến trình bị kill cưỡng bức hoặc máy tắt đột ngột có thể phải dọn các container `djm-demo-*` thủ công.
