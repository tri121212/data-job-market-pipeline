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
