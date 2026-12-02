# Báo cáo ngày 9 — Dimensions

Ngày 02/12/2026: tạo bốn bảng dimension trong `analytics_marts`, dựa trên staging.

- `dim_company`: một dòng theo source và company_id; nếu thiếu ID, dùng tên chữ thường làm fallback. Với nhiều tên cùng ID, chọn bản ghi quan sát gần nhất, hòa bằng source_id. Khóa là surrogate key dbt-utils.
- `dim_skill`: một dòng mỗi skill canonical; `dim_location`: một dòng mỗi nhóm địa điểm staging. Cả hai dùng surrogate key.
- `dim_date`: một dòng mỗi ngày từ ngày first_seen/posted sớm nhất đến ngày hiện tại hoặc ngày posted/valid_through muộn nhất; khóa là chính ngày.
- Các khóa được kiểm tra unique và not-null. Facts và test relationship thuộc ngày 10. Fallback theo tên không tự hợp nhất công ty khi đổi tên hoặc có ID về sau; cần cân nhắc khi phân tích lịch sử.

## Kiểm chứng

```text
make test: 74 passed, 1 skipped (test PostgreSQL cần TEST_POSTGRES_DSN)
make lint: All checks passed!
dbt build: PASS=39 WARN=0 ERROR=0 SKIP=0 TOTAL=39
PostgreSQL: company=52, skill=139, location=3, date=2267
date: 2020-10-17 → 2026-12-31
Staging: 104 postings, 52 company keys, 139 skills, 3 locations
Staging không có dimension tương ứng: company=0, location=0, first_seen=0, posted=0, skill=0
```

Đây là ảnh chụp lúc kiểm tra. Không thay đổi raw.
