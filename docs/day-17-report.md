# Báo cáo ngày 17 — Chất lượng dữ liệu và cảnh báo

Ngày 04/12/2026: bổ sung kiểm tra cho pipeline launchd và email dùng cấu hình SMTP hiện có tại `.env.airflow`. Email thử gửi đến địa chỉ cảnh báo đã cấu hình, không đưa thông tin đăng nhập vào repo. SMTP trả thành công và chủ dự án xác nhận đã nhận được email thử đầu tiên.

## Các kiểm tra

- Số dòng `raw.job_postings` trong khoảng 1–1.000.000; cận trên có thể đổi bằng `DJM_QUALITY_MAX_ROWS`.
- `max(last_seen_at)` không cũ hơn 24 giờ và không ở tương lai quá 5 phút. Đây là thời điểm loader ghi, không chứng minh nguồn có tin mới; replay có thể làm mới timestamp.
- Số dòng nạp của lượt hiện tại không giảm hơn 30% so với lượt hoàn tất cuối cùng trong log ngày trước. Nếu thiếu log thành công ngày trước thì ghi rõ bỏ qua phép so sánh; log lưu cục bộ có thể bị xóa. Không so sánh số tin mới, vì tin mới ít hoặc bằng 0 có thể bình thường.
- `dbt source freshness` và `dbt build` vẫn chạy; kiểm tra ngày 17 chạy sau build. Lỗi scrape vẫn cho phép tải phần đã thu thập, sau đó báo lượt chạy thất bại.

## Bằng chứng

Lượt sáng 04/12: raw 113 dòng; lượt hiện tại nạp 38 dòng so với 29 dòng từ ngày trước, `quality.passed`. PostgreSQL tạm chứa 1 dòng quá 24 giờ: kiểm tra phát hiện freshness lỗi và trả mã 1. Một pipeline tạm với lỗi giả lập cũng trả mã 1 và gọi cảnh báo ở bước `data_quality`. SMTP báo `alert.sent` cho thư thử ghi rõ đây là giả lập; chủ dự án xác nhận đã nhận. Một lần thử tiếp theo chạy bản sao pipeline với các bước Docker/make và bước kiểm tra chất lượng được giả lập: pipeline thoát mã 1, gọi script email thật ở chế độ thử và SMTP báo `alert.sent`. Việc nhận email thứ hai chưa được xác nhận.

## Giới hạn vận hành

Cảnh báo chỉ gửi được khi script đã khởi chạy, Python/cấu hình còn hoạt động và có mạng. Máy tắt, launchd không khởi chạy, mất mạng hoặc Gmail lỗi có thể khiến không nhận email; lỗi gửi chỉ được ghi log. So sánh theo số dòng nạp không chứng minh đầy đủ độ bao phủ nguồn. Ngưỡng là ngưỡng ban đầu cần theo dõi thực tế. Ngày 15 vẫn chưa tích hợp khóa chống chạy chồng.
