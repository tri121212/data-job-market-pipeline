# Báo cáo ngày 22 — dashboard streaming

Dashboard Streamlit tại `crypto_streaming/dashboard.py` đọc PostgreSQL streaming của ngày 21 bằng tài khoản chỉ đọc, hiển thị OHLC và khối lượng mỗi phút, chọn mã và tự truy vấn lại sau 30 giây khi trình duyệt mở. Hiển thị tối đa 240 cửa sổ mới nhất, múi giờ UTC. Hướng dẫn tạo role và chạy: [README streaming](../crypto_streaming/README.md#ngày-22-dashboard-streaming).

## Kiểm chứng

Kiểm thử trên PostgreSQL tạm và dữ liệu mô phỏng: 3 cửa sổ ban đầu; chèn thêm một cửa sổ, dashboard tự cập nhật lên 4 mà không reload thủ công. Sau đó thêm một cửa sổ: SQL `candles=5 volume=25`. Tài khoản thử trả `can_read=t can_update=f`. Chạy `check_reliable.py` qua sink ngày 21 trên DB thử: `late_event=PASS duplicate_replay=PASS conflicting_event_rollback=PASS candles=2`; sink và dashboard dùng cùng bảng `stream_candles`.

[Ảnh dashboard với dữ liệu giả](day-22-dashboard.jpg) và [GIF cập nhật từ 4 lên 5 cửa sổ](day-22-demo.gif). Không lưu dữ liệu thực hoặc mật khẩu trong ảnh/đoạn demo.

Giới hạn: đây là đầu ra PostgreSQL, không phải Parquet ngày 20; không chứng minh exactly-once từ nguồn WebSocket. Khi pipeline hoặc database dừng, dashboard không có dữ liệu mới. Cần cấp role SELECT riêng trên database streaming khi triển khai và không đưa mật khẩu vào repo.

Kiểm tra trước commit: `make test` thành công (3 test PostgreSQL cô lập bỏ qua do chưa cấu hình DSN), `make lint` báo `All checks passed!`, `make dbt-build` báo `PASS=69 WARN=0 ERROR=0`; kiểm tra format báo `80 files already formatted`.
