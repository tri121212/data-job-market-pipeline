# Báo cáo ngày 14 — replay theo ngày

Ngày 03/12/2026: DAG truyền `{{ ds }}` cho bước chuẩn bị partition và loader theo múi giờ Việt Nam. Với ngày hiện tại, bước chuẩn bị crawl; với ngày cũ, bước này chỉ xác nhận partition đã lưu, không crawl nội dung hiện tại rồi ghi nhầm thành lịch sử. Partition cũ thiếu hoặc ngày tương lai sẽ báo lỗi.

Loader giữ `dt` và payload của ngày mới nhất khi nạp partition cũ, đồng thời cập nhật `first_seen_dt` nếu tìm được partition sớm hơn. Replay vẫn cập nhật `last_seen_at`. DAG tiếp tục chạy thủ công, không đặt lịch và `catchup=False` để không chạy trùng launchd; lập lịch và `catchup` thuộc ngày 15.

## Kiểm chứng

- Airflow `dags test` với metadata Airflow, PostgreSQL warehouse và bucket MinIO **tạm, riêng**: bảy ngày 26/11–02/12 đều thành công, chạy lại 26/11 thành công.
- Dữ liệu mẫu: 7 partition, 1 ID chung; SQL sau replay: `rows=1`, `distinct_id=1`, `first_seen_dt=2026-11-26`, `dt=2026-12-02`, `title=Backend Engineer 6`. Tài nguyên kiểm thử được xóa sau chạy.
- Test PostgreSQL riêng: dừng tiến trình sau khi thực thi upsert nhưng trước commit; transaction được rollback; thử lại hai lần còn một dòng. Đây là mô phỏng dừng transaction, chưa phải kill task Airflow qua UI.
- `make test`, `make lint`, `make dbt-build`: xem kết quả kiểm tra thực tế trong phiên triển khai; dbt `PASS=69`.

## Sự cố trong lượt thử đầu

Lệnh `airflow dags test` đầu tiên dùng metadata Airflow thật trong khi scheduler đang chạy, dù bucket và database của lệnh thử là tạm. Scheduler cũng nhận một số run thử, dẫn đến hai tiến trình cùng chạy `dbt deps` và một lỗi thư mục; đồng thời loader thật nạp lại partition 26/11 và 30/11 (61 + 31 lượt cập nhật, chồng lặp giữa hai ngày). Đã pause DAG trước khi chạy lại với metadata riêng.

Sau sự cố, 77 bản ghi thật có `last_seen_at` cập nhật trong khoảng thử nghiệm. Đối chiếu 107 dòng PostgreSQL với các partition MinIO: `missing=0`, `latest_dt_or_payload_diff=0`, `first_seen_diff=0`; 107 ID phân biệt và fact có 107 dòng. Không khôi phục thủ công `last_seen_at`. Các run thử đã xuất hiện trong metadata Airflow thật và được giữ lại để có dấu vết.
