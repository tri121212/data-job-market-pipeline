# Báo cáo ngày 19 — Kafka và dữ liệu streaming

Ngày 05/12/2026: bổ sung project học tập `crypto_streaming/` trong repo; có Compose riêng chạy Kafka KRaft một broker, producer WebSocket và consumer CLI. Pipeline tuyển dụng không dùng Kafka này.

## Kiểm chứng

- Nhận sự kiện `trade` công khai qua WebSocket, gửi vào `crypto.trades`; consumer đọc 10 sự kiện với key `BTCUSDT`, `event_time_ms` và offset liên tiếp 0–9.
- Chạy lại producer giới hạn 5 sự kiện: xác nhận Kafka báo `delivered` tại offset 10–14, tiến trình thoát mã 0.
- Hai unit test kiểm tra chuyển đổi trade và bỏ qua sự kiện không phải trade.

## Giới hạn

Đây là thử nghiệm ngắn, chưa chứng minh hoạt động liên tục dài hạn, phục hồi mọi sự kiện khi mất kết nối hay exactly-once. Consumer là CLI quan sát, mỗi lượt dùng group mới và không commit offset. Một broker và volume cục bộ không có dự phòng. Không cần API key hay tài khoản; chỉ đọc dữ liệu công khai. Ngày 20–22 (Spark, xử lý trễ/trùng, dashboard) chưa thực hiện.
