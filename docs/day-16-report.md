# Báo cáo ngày 16 — Metabase (đang thực hiện)

Ngày 03/12/2026: đã chạy Metabase v0.65.7 ở localhost:3000 cùng PostgreSQL metadata riêng, tạo dashboard gồm xu hướng kỹ năng theo ngày lần đầu thấy, lương trung vị theo kỹ năng (VND/tháng), và công ty có nhiều tin nhất.

SQL kiểm tra trước khi vẽ: 107 tin, 139 kỹ năng, 41 nhóm lương VND/tháng, 52 công ty. Ba truy vấn Metabase lần lượt trả 12, 15 và 15 dòng. Role djm_metabase_reader có SELECT trên marts, không có UPDATE trên mart hoặc SELECT trên raw.job_postings. Lương chỉ tính tin có lương và không đại diện toàn thị trường.

## Mở dashboard trên máy

Cần Docker Desktop, warehouse đã chạy và dbt đã build. Chạy `make metabase-up`, mở http://localhost:3000. Trên máy hiện tại, tài khoản cục bộ dùng email admin@example.com; mật khẩu ở biến DJM_METABASE_ADMIN_PASSWORD trong .env.metabase. Ở máy mới, Metabase yêu cầu tự tạo admin lần đầu; sau khi tạo admin có thể dựng lại dashboard bằng lệnh bên dưới. Không đưa file này vào Git hoặc chia sẻ trong chat. Để xem mật khẩu tại máy, chạy:

```bash
cd /Users/minh_tri/Projects/data-job-market-pipeline
awk -F= '/^DJM_METABASE_ADMIN_PASSWORD=/{print $2}' .env.metabase
```

Lệnh `make metabase-down` dừng Metabase và PostgreSQL metadata riêng, không xóa volume. Dashboard đang lưu trong volume cục bộ. Repo có script dựng lại định nghĩa ba biểu đồ, sau khi tạo admin và cấu hình warehouse:

```bash
make metabase-up
make metabase-dashboard
```

Lệnh yêu cầu email và mật khẩu admin, không lưu mật khẩu. Nếu dashboard cùng tên đã có thì lệnh giữ nguyên; nếu có biểu đồ trùng tên nhưng thiếu dashboard thì dừng để tránh ghi đè. Không chạy lệnh xóa volume nếu chưa sao lưu.

## Cần làm tiếp

Đã kiểm tra ba biểu đồ trên giao diện. Chưa lưu được ảnh dashboard; đã thử dựng lại thành công trên Metabase mới chạy trong container tạm, dùng metadata độc lập và kết nối tài khoản chỉ đọc. Ba biểu đồ dựng lại trả lần lượt 12, 15, 15 dòng, khớp các truy vấn SQL trực tiếp; chạy script lần hai nhận ra dashboard đã có và giữ nguyên. Container thử đã dừng. Không tính ngày 16 hoàn tất cho đến khi các việc đó được kiểm chứng. Ngày 15 vẫn còn khóa chống chạy chồng chưa tích hợp.

## Đối chiếu PostgreSQL ngày 04/12/2026

```text
postings 107
skills 139
salary_vnd_month 41
companies 52
reader_raw False
reader_marts_write False
query_rows Xu hướng kỹ năng theo ngày 12
query_rows Lương trung vị theo kỹ năng (VND/tháng) 15
query_rows Công ty đăng nhiều tin nhất 15
```
