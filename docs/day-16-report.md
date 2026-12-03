# Báo cáo ngày 16 — Metabase (đang thực hiện)

Ngày 03/12/2026: đã chạy Metabase v0.65.7 ở localhost:3000 cùng PostgreSQL metadata riêng, tạo dashboard gồm xu hướng kỹ năng theo ngày lần đầu thấy, lương trung vị theo kỹ năng (VND/tháng), và công ty có nhiều tin nhất.

SQL kiểm tra trước khi vẽ: 107 tin, 139 kỹ năng, 41 nhóm lương VND/tháng, 52 công ty. Ba truy vấn Metabase lần lượt trả 12, 15 và 15 dòng. Role djm_metabase_reader có SELECT trên marts, không có UPDATE trên mart hoặc SELECT trên raw.job_postings. Lương chỉ tính tin có lương và không đại diện toàn thị trường.

## Mở dashboard trên máy

Cần Docker Desktop, warehouse đã chạy và dbt đã build. Chạy `make metabase-up`, mở http://localhost:3000. Trên máy hiện tại, tài khoản cục bộ dùng email admin@example.com; mật khẩu ở biến DJM_METABASE_ADMIN_PASSWORD trong .env.metabase. Ở máy mới, Metabase yêu cầu tự tạo admin lần đầu; script hiện chưa tự tạo dashboard hay admin. Không đưa file này vào Git hoặc chia sẻ trong chat. Để xem mật khẩu tại máy, chạy:

```bash
cd /Users/minh_tri/Projects/data-job-market-pipeline
awk -F= '/^DJM_METABASE_ADMIN_PASSWORD=/{print $2}' .env.metabase
```

Lệnh `make metabase-down` dừng Metabase và PostgreSQL metadata riêng, không xóa volume. Dashboard đang lưu trong volume cục bộ; repo chưa có cơ chế tái tạo tự động dashboard khi tạo máy mới hoặc mất volume. Không chạy lệnh xóa volume nếu chưa sao lưu.

## Cần làm tiếp

Kiểm tra giao diện dashboard thực tế, chụp ảnh đưa vào README và xác nhận dashboard dễ khôi phục từ repo. Không tính ngày 16 hoàn tất cho đến khi các việc đó được kiểm chứng. Ngày 15 vẫn còn khóa chống chạy chồng chưa tích hợp.
