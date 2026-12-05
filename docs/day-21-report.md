# Báo cáo ngày 21 — sự kiện trễ và trùng

Ngày 05/12/2026: thêm job Spark `foreachBatch` với checkpoint MinIO riêng và PostgreSQL streaming riêng. Bảng `stream_events` dùng khóa `(symbol, trade_id)`; `stream_candles` dùng `(symbol, window_ms)`. Giao dịch PostgreSQL khóa cập nhật, ghi sự kiện mới và tính lại những cửa sổ bị ảnh hưởng. Sự kiện trùng nội dung được bỏ; trùng ID nhưng khác nội dung làm rollback.

## Kiểm chứng

- Test sink trên PostgreSQL cô lập: `late_event=PASS duplicate_replay=PASS conflicting_event_rollback=PASS candles=2`; cửa sổ đầu `open=100 high=110 low=90 close=90 volume=6 trades=3`.
- Qua Kafka → Spark → PostgreSQL: đưa dữ liệu mới hơn vào trước, rồi sự kiện của cửa sổ cũ trễ gần 6 phút cùng bản trùng. Sau batch trễ, SQL: 3 sự kiện duy nhất, 2 cửa sổ; cửa sổ cũ `open=100 high=100 low=90 close=90 volume=3 trades=2`.
- Chạy lại Spark bằng cùng checkpoint và gửi lại bản cũ cùng sự kiện trễ mới; số sự kiện duy nhất là 4, vẫn 2 cửa sổ; cửa sổ đầu `open=100 high=100 low=90 close=95 volume=7 trades=3`, log `batch=2 inserted=1 updated_windows=1`.

## Giới hạn

Đây là thử nghiệm cục bộ. Sink PostgreSQL có hành vi idempotent theo khóa khi replay, không chứng minh exactly-once end-to-end từ nguồn ngoài, Kafka hoặc khi lỗi mọi vị trí. Job mới không giới hạn độ trễ theo watermark và lưu sự kiện vô hạn: cần chính sách lưu trữ, tối ưu và dữ liệu lỗi trước khi vận hành thật. Bản Parquet ngày 20 vẫn dùng watermark 2 phút và không tự nhận các cập nhật của job mới. CI test sink trên PostgreSQL service; CI chưa chạy Kafka/Spark/MinIO end-to-end.
