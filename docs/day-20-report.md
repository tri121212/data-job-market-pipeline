# Báo cáo ngày 20 — Spark Structured Streaming

Ngày 05/12/2026: nối Kafka → Spark 3.5.3 → Parquet trong MinIO riêng, checkpoint cùng bucket thử nghiệm; cửa sổ 1 phút, watermark 2 phút theo thời gian giao dịch UTC. Open/close theo `(trade_time, trade_id)`, giá và lượng là decimal, phân vùng `dt/hour`. Bản ghi không hợp lệ bị bỏ.

## Kết quả kiểm chứng

- Gửi 5 sự kiện giả, trong đó 4 cùng cửa sổ và 1 sự kiện sau đó đẩy watermark. Đọc Parquet bằng PyArrow độc lập:
  `open=110 high=110 low=90 close=90 volume=10 trades=4`.
- Dừng Spark, khởi động lại với checkpoint cũ, gửi thêm 2 sự kiện giả. Đọc Parquet: 2 cửa sổ, cửa sổ ban đầu giữ 4 giao dịch; cửa sổ tiếp theo có `open=115 high=120 low=115 close=120 volume=2 trades=2`.
- Dữ liệu công khai thật: đọc lại Parquet thấy hai cửa sổ UTC 07:37 và 07:38 với lần lượt 2.997 và 5.080 sự kiện; đây là phép thử ngắn, chưa đối chiếu toàn bộ với nguồn.
- `check_spark.py`: `candle_test=PASS open=110 high=110 low=90 close=90 volume=10 trades=4` (bao gồm loại giá sai).
- Container và volume thử nghiệm được dọn sau kiểm tra; dữ liệu tuyển dụng không được sử dụng làm đầu vào.

## Giới hạn

Append mode chỉ ghi cửa sổ hoàn tất sau khi watermark tiến qua cửa sổ; khi luồng dừng, cửa sổ cuối có thể chưa được ghi. Phép thử restart ở trên không chứng minh exactly-once khi lỗi giữa commit hoặc trùng tại nguồn. Watermark 2 phút không đảm bảo xử lý sự kiện trễ 5 phút; yêu cầu roadmap ngày 21 cần xem lại trước khi khẳng định. CI chạy phép thử Spark trên dữ liệu tĩnh, chưa chạy tích hợp Kafka và MinIO. Kafka/MinIO/Spark chỉ chạy cục bộ để học, không phải cấu hình production.
