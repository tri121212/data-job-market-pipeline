# Báo cáo ngày 15 — lịch và retry (đang thực hiện)

Ngày 03/12/2026: chuẩn bị lịch Airflow 23:00 giờ Việt Nam bằng timetable dùng thời điểm kích hoạt làm ngày logic. Theo mặc định lịch **tắt**, `catchup=False`, `max_active_runs=1`; launchd vẫn chạy 7:00. Cấu hình mỗi task retry tối đa 3 lần, cách nhau 5 phút.

Kiểm tra timetable Airflow thực trong tiến trình riêng: `run_after=2026-12-03 23:00:00+07:00`, `logical_date=2026-12-03 23:00:00+07:00`. Kiểm thử DAG xác nhận cấu hình mặc định tắt và tùy chọn bật, thứ tự task và tham số retry. Chưa kiểm chứng retry bằng một task Airflow thất bại thật.

Cảnh báo lỗi: **chưa triển khai**, đang chờ lựa chọn kênh và thông tin cấu hình. Chưa bật lịch Airflow vì chưa có khóa dùng chung với launchd và chưa xác nhận thay thế clock guard.
