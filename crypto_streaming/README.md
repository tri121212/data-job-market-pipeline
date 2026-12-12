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

## Ngày 21: xử lý trễ và trùng trong PostgreSQL cô lập

Lựa chọn chạy thêm job `reliable`: đọc cùng topic Kafka, ghi sự kiện vào PostgreSQL riêng theo khóa `(symbol, trade_id)` và cập nhật bảng `stream_candles` theo `(symbol, window_ms)` trong cùng giao dịch. Gửi lại cùng ID và nội dung không làm tăng số dòng; ID trùng nhưng nội dung khác báo lỗi và rollback cả batch. Khi sự kiện mới tới muộn, job tính lại cửa sổ bị ảnh hưởng từ các sự kiện đã lưu. Luồng này giữ sự kiện không giới hạn thời gian và **không dùng watermark 2 phút**; output của nó là PostgreSQL, độc lập với Parquet ngày 20.

Từ `crypto_streaming/`, thiết lập các biến MinIO như hướng dẫn ngày 20, rồi chạy trong zsh:

```bash
read -rs 'STREAM_DB_PASSWORD?Mật khẩu PostgreSQL thử nghiệm: '
echo
export STREAM_DB_PASSWORD
../.venv/bin/pip install psycopg2-binary==2.9.10
docker compose --profile reliable up -d kafka stream-minio stream-db
docker compose exec kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka:9092 --create --if-not-exists --topic crypto.trades --partitions 1 --replication-factor 1
../.venv/bin/python setup_bucket.py
docker compose --profile reliable build reliable
docker compose --profile reliable run --rm --no-deps reliable
```

Cần đợi dịch vụ sẵn sàng và tạo bucket trước khi chạy job. Mật khẩu PostgreSQL được lưu vào volume khi tạo lần đầu; giữ cùng mật khẩu và volume để khởi động lại. Tạo sự kiện bằng producer hoặc fixture thử nghiệm ở môi trường riêng. Xem kết quả:

```bash
docker compose --profile reliable exec stream-db psql -U stream -d stream -c 'SELECT symbol, to_timestamp(window_ms / 1000.0) AS window_utc, open, high, low, close, volume, trades FROM stream_candles ORDER BY window_ms DESC LIMIT 10;'
../.venv/bin/python check_reliable.py
```

`check_reliable.py` tạo dữ liệu giả với mã ngẫu nhiên và ghi vào PostgreSQL streaming tại localhost:15434; chỉ chạy trên môi trường thử nghiệm. Muốn dừng, Ctrl+C ở job rồi `docker compose --profile reliable stop`. Không xóa volume nếu cần giữ dữ liệu/checkpoint.

Giới hạn: `foreachBatch` có thể gọi lại; khóa sự kiện và transaction làm lượt thử replay trở nên idempotent trong PostgreSQL, không chứng minh exactly-once từ nguồn WebSocket. Nếu nguồn không gửi sự kiện khi mất kết nối thì hệ thống không tự khôi phục. Dữ liệu không hợp lệ bị lọc, chưa có hàng đợi xử lý lỗi. Job chỉ phù hợp demo: batch tối đa 5.000 bản ghi được xử lý tuần tự ở driver; lưu vô hạn, không có chính sách dọn, và mỗi lần trễ phải tính lại cửa sổ. Hai job cùng dùng topic nhưng checkpoint và output riêng; không chạy hai bản `reliable` cùng checkpoint.

## Ngày 22: dashboard streaming

Dashboard Streamlit đọc `stream_candles` của job ngày 21 trong PostgreSQL streaming riêng. Mỗi phiên trình duyệt tự truy vấn lại sau 30 giây, hiển thị tối đa 240 cửa sổ gần nhất, theo UTC. Job ngày 20 ghi Parquet riêng và không cập nhật dashboard này.

Trước tiên chạy PostgreSQL streaming và job reliable theo hướng dẫn ngày 21, đợi bảng `stream_candles` được tạo. Tạo tài khoản chỉ đọc **trong PostgreSQL streaming**, chạy một lần tại `crypto_streaming/`:

```bash
docker compose --profile reliable exec stream-db psql -U stream -d stream
```

Trong `psql`:

```sql
CREATE ROLE stream_dashboard LOGIN;
\password stream_dashboard
GRANT CONNECT ON DATABASE stream TO stream_dashboard;
GRANT USAGE ON SCHEMA public TO stream_dashboard;
GRANT SELECT ON TABLE public.stream_candles TO stream_dashboard;
```

Nhập mật khẩu ở lời nhắc `\password`, sau đó `\q` để thoát; nếu role đã tồn tại thì không tạo lại, kiểm tra quyền và dùng mật khẩu đã đặt. Giữ mật khẩu riêng, không đưa vào Git. Từ thư mục gốc repo, tạo môi trường dashboard riêng bên trong `.venv` hiện có:

```bash
python3.12 -m venv .venv/dashboard
.venv/dashboard/bin/pip install -r crypto_streaming/requirements-dashboard.txt
read -rs 'PGPASSWORD?Mật khẩu tài khoản stream_dashboard: '
echo
export PGPASSWORD
export STREAM_DASHBOARD_DSN='host=127.0.0.1 port=15434 dbname=stream user=stream_dashboard'
.venv/dashboard/bin/streamlit run crypto_streaming/dashboard.py --server.address 127.0.0.1 --server.port 8501
```

Mở `http://localhost:8501`; dừng bằng Ctrl+C và chạy `unset PGPASSWORD STREAM_DASHBOARD_DSN` trong terminal. Dashboard báo rõ nếu DB chưa sẵn sàng hoặc chưa có dữ liệu. Không chia sẻ cổng ra mạng; khuyến nghị chỉ cấp role này quyền SELECT đã nêu. Xem bằng chứng thử và giới hạn tại [báo cáo ngày 22](../docs/day-22-report.md).
