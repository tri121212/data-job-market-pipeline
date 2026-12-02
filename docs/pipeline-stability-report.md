# Báo cáo ổn định pipeline — 02/12/2026

- Crawler xác thực XML sitemap, chấp nhận `urlset` rỗng và báo lỗi với XML hỏng, root hoặc URL không mong đợi; không ghi đè object cũ khi sitemap rỗng.
- Thêm `make dbt-freshness` sau loader trong daily script; lỗi freshness khiến lượt chạy thất bại. Lượt chạy 7:00 tiếp theo chưa được kiểm chứng.
- State lịch sử không sửa tay. Các trang trước đó nằm trong `failed_pages` chỉ được đánh giá lại nếu chạy lại đúng `--date`; chưa tự retry partition cũ.
- Kiểm chứng trên máy: `make test` hoàn tất (1 test Postgres cô lập bỏ qua khi thiếu DSN), `make lint` đạt, `make dbt-build` PASS=22, `make dbt-freshness` PASS và `bash -n scripts/daily_pipeline.sh` đạt.
- Không chạy lại backfill hoặc sửa dữ liệu raw trong bước này.
