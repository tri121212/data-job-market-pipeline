# Báo cáo ngày 15 — lịch và retry (đang thực hiện)

Ngày 03/12/2026: chuẩn bị lịch Airflow 23:00 giờ Việt Nam bằng timetable dùng thời điểm kích hoạt làm ngày logic. Theo mặc định lịch **tắt**, `catchup=False`, `max_active_runs=1`; launchd vẫn chạy 7:00. Cấu hình mỗi task retry tối đa 3 lần, cách nhau 5 phút.

Kiểm tra timetable Airflow thực trong tiến trình riêng: `run_after=2026-12-03 23:00:00+07:00`, `logical_date=2026-12-03 23:00:00+07:00`. Kiểm thử DAG xác nhận cấu hình mặc định tắt và tùy chọn bật, thứ tự task và tham số retry. Đã thử task scrape thất bại trên metadata SQLite tạm, không chạm kho dữ liệu thật; đặt khoảng chờ bằng 0 chỉ trong phép thử để quan sát đủ ba lần retry.

## Cảnh báo email Airflow

Khi có `DJM_ALERT_EMAIL`, các task Airflow gửi email nếu thất bại sau khi hết retry, không gửi khi đang retry; không có địa chỉ thì tính năng gửi email tắt. Test DAG thật với metadata Airflow và bucket riêng cố ý làm task thất bại: `test_dag_state=failed local_email_count=1` ở SMTP giả trong container, không gửi email ra ngoài. Lượt thử ban đầu đặt retry=0; sau đó đã thử đủ ba lần retry với metadata SQLite tạm và Gmail thật. Không có SMTP giả hoặc thông tin Gmail trong repo.

Cảnh báo này **chỉ áp dụng cho DAG Airflow**; job launchd lúc 7:00, lỗi scheduler hoặc máy tắt chưa có cảnh báo email. Chủ dự án xác nhận đã nhận thư cảnh báo từ task thất bại sau ba lần retry. Chưa hoàn thành toàn bộ ngày 15 vì lịch vẫn tắt và SLA chưa được kiểm chứng với scheduler. Chưa bật lịch Airflow vì chưa có khóa dùng chung với launchd và chưa xác nhận thay thế clock guard.

## Cấu hình Gmail tại máy

1. Với tài khoản Gmail dự định dùng để gửi, kiểm tra xác minh hai bước và tạo mật khẩu ứng dụng nếu tài khoản hỗ trợ. [Hướng dẫn của Google](https://support.google.com/accounts/answer/185833). Không chia sẻ mật khẩu hoặc token trong chat.
2. Mở `.env.airflow` tại thư mục dự án bằng trình soạn thảo tại máy và thêm các dòng dưới đây, thay giá trị mẫu. Không commit hay gửi file này cho người khác. Mật khẩu ứng dụng nhập liền, không kèm dấu cách hiển thị.

```dotenv
DJM_ALERT_EMAIL=dia_chi_nhan@example.com
AIRFLOW__SMTP__SMTP_HOST=smtp.gmail.com
AIRFLOW__SMTP__SMTP_PORT=587
AIRFLOW__SMTP__SMTP_STARTTLS=True
AIRFLOW__SMTP__SMTP_SSL=False
AIRFLOW__SMTP__SMTP_USER=dia_chi_gui@gmail.com
AIRFLOW__SMTP__SMTP_PASSWORD=MAT_KHAU_UNG_DUNG
AIRFLOW__SMTP__SMTP_MAIL_FROM=dia_chi_gui@gmail.com
```

Gmail dùng SMTP `smtp.gmail.com`, cổng 587 với STARTTLS và xác thực; xem [hướng dẫn SMTP của Google](https://support.google.com/mail/answer/7104828). Tài khoản trường học/gia đình có thể không hỗ trợ mật khẩu ứng dụng; khi đó cần kiểm tra với quản trị viên hoặc chọn dịch vụ gửi khác.

3. Sau khi cấu hình, khởi động lại các dịch vụ Airflow để nạp biến; cần kiểm tra việc nhận mail bằng một task thử cô lập trước khi coi cảnh báo hoạt động. Không dùng `airflow dags test` với metadata Airflow thật đang chạy scheduler; xem [báo cáo ngày 14](day-14-report.md).

## Retry và SLA — cập nhật 03/12/2026

Phép thử cô lập thực thi task scrape với lệnh cố ý thất bại, dùng SQLite metadata tạm và khoảng chờ 0 giây; cấu hình thực vẫn là 3 lần retry, cách nhau 5 phút. Kết quả: `RETRY_STATES=up_for_retry,up_for_retry,up_for_retry,failed`, `CONFIGURED_RETRIES=3`. Chủ dự án xác nhận đã nhận email cảnh báo. Phép thử gọi task instance tuần tự, chưa kiểm chứng scheduler tự xếp lịch từng lần retry hoặc thời gian chờ 5 phút thực tế.

Task dbt cuối DAG có SLA 1 giờ kể từ thời điểm logic của lượt chạy theo lịch; Airflow gửi email đến địa chỉ task nếu SLA bị vi phạm. SLA Airflow 2.9 không áp dụng cho lượt chạy thủ công, có giới hạn với task chưa từng thành công, và chưa được kiểm chứng bằng scheduler. Lịch Airflow 23:00 vẫn tắt vì chưa có khóa dùng chung với launchd; khi scheduler/máy tắt cũng không có cảnh báo. Xem [tài liệu Airflow về SLA](https://airflow.apache.org/docs/apache-airflow/2.9.3/core-concepts/tasks.html#slas).
