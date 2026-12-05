# Streaming giao dịch công khai — ngày 19

Project học tập độc lập: WebSocket dữ liệu công khai → producer → Kafka KRaft → consumer CLI. Không cần tài khoản hay khóa API. Đây là ví dụ phát triển cục bộ, broker một nút và dữ liệu trong volume Docker, không phải cấu hình production.

## Chạy trên máy

Cần Docker Desktop, Python 3.12 và kết nối mạng. Từ thư mục này:

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
docker compose up -d
docker compose exec kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka:9092 --create --if-not-exists --topic crypto.trades --partitions 1 --replication-factor 1
.venv/bin/python producer.py
```

Đợi Kafka khởi động trước khi tạo topic; nếu báo chưa kết nối được, chạy lại lệnh tạo topic. Mở terminal thứ hai tại cùng thư mục:

```bash
.venv/bin/python consumer.py --from-beginning
```

Dừng từng chương trình bằng Ctrl+C. Với lượt thử giới hạn, dùng `producer.py --limit 10` và `consumer.py --from-beginning --limit 10`. Consumer mặc định chỉ đọc sự kiện sau khi tham gia; `--from-beginning` đọc toàn bộ dữ liệu còn được giữ trong topic. Mỗi lần chạy consumer tạo group mới và không commit offset: đây là công cụ quan sát, không đảm bảo xử lý đúng một lần.

```bash
.venv/bin/python -m unittest check_producer -v
docker compose stop
```

`docker compose stop` giữ volume Kafka. Không xóa volume nếu cần giữ dữ liệu. Cổng ngoài mặc định chỉ mở ở `127.0.0.1:19092`; listener `kafka:9092` dành cho container cùng mạng. Giá và khối lượng được giữ dạng chuỗi để tránh sai số số thực; timestamp là mili giây Unix UTC. `enable.idempotence` chỉ bảo vệ một số trường hợp gửi lại của producer, không đảm bảo exactly-once qua các lần chạy hoặc reconnect WebSocket. Mất kết nối WebSocket có thể làm thiếu sự kiện; chưa có cơ chế backfill hay deduplicate.

Nguồn API: [Binance Spot WebSocket](https://developers.binance.com/docs/binance-spot-api-docs/web-socket-streams); [Apache Kafka Docker](https://kafka.apache.org/39/getting-started/quickstart/).

## Ngày 20: Spark Structured Streaming

Spark đọc `crypto.trades`, nhóm theo thời gian giao dịch UTC mỗi phút, tính open/high/low/close bằng thời gian và `trade_id` để phá hòa, cộng volume; ghi Parquet theo `dt/hour` và lưu checkpoint vào MinIO **riêng của project streaming**. Decimal giữ 8 chữ số sau dấu thập phân. Bản ghi sai định dạng hoặc giá/khối lượng không dương bị loại.

Chạy tại `crypto_streaming/`; cần `.venv` của repo chính đã cài boto3, Docker Desktop và mạng tải connector Maven. Tạo thông tin đăng nhập cho MinIO thử nghiệm, không đưa vào Git:

```bash
read -r 'STREAM_S3_ACCESS_KEY?Tên đăng nhập MinIO thử nghiệm: '
read -rs 'STREAM_S3_SECRET_KEY?Mật khẩu MinIO thử nghiệm (ít nhất 8 ký tự): '
echo
export STREAM_S3_ACCESS_KEY STREAM_S3_SECRET_KEY
docker compose --profile spark up -d kafka stream-minio
docker compose exec kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka:9092 --create --if-not-exists --topic crypto.trades --partitions 1 --replication-factor 1
../.venv/bin/python setup_bucket.py
docker compose --profile spark run --rm --no-deps spark
```

Chờ Kafka/MinIO khởi động trước khi tạo topic/bucket. Chạy producer ngày 19 trong terminal khác để có sự kiện. Giữ cùng thông tin đăng nhập và volume khi khởi động lại. Spark tải connector khi chạy và có thể mất vài phút; không chạy hai Spark job cùng checkpoint. Cổng MinIO thử nghiệm chỉ nghe `127.0.0.1:19000`. Dùng `docker compose --profile spark stop` để dừng các dịch vụ streaming; volume vẫn được giữ. `docker compose down -v` sẽ xóa toàn bộ dữ liệu streaming, chỉ dùng khi chủ động muốn xóa.

Chạy kiểm tra phép tính độc lập:

```bash
docker run --rm -v "$PWD:/app:ro" --entrypoint /opt/spark/bin/spark-submit apache/spark:3.5.3-python3 --master 'local[2]' /app/check_spark.py
```

Watermark trễ 2 phút theo **event time**; append mode chỉ xuất cửa sổ sau khi watermark vượt cuối cửa sổ, không đảm bảo có kết quả ngay sau 2 phút đồng hồ nếu không có sự kiện mới. Checkpoint giúp thử phục hồi nhưng không tự loại sự kiện trùng ở nguồn; chưa kiểm thử exactly-once tổng thể, lỗi giữa lúc commit hoặc vận hành dài hạn. MinIO/S3 giả lập, một broker và một node Spark phục vụ học tập; không dùng dữ liệu nhạy cảm.
