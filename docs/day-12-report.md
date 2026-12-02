# Báo cáo ngày 12 — dbt docs và lineage

Ngày 02/12/2026: bổ sung mô tả cho dimensions, facts, marts và các khóa chính; sửa mô tả salary_min trong staging để không mặc định mọi mức lương đều theo tháng. Nội dung tiếng Anh cũ của staging được giữ nguyên ở các mục không sửa.

```text
dbt docs generate: Catalog written to dbt/target/catalog.json
manifest: models=12, có mô tả=12, có quan hệ phụ thuộc=12
```

Để xem tài liệu tương tác, chạy `make dbt-docs`, mở địa chỉ được in ra và chọn biểu tượng lineage. `dbt/target` là artifact sinh ra, không commit.

```text
raw.job_postings → stg_job_postings ─→ dim_company / dim_location / dim_date
                  └→ stg_job_skills ─→ dim_skill
staging + dimensions → fct_job_postings + fct_job_skills
facts + dimensions → mart_skill_demand / mart_salary_by_skill / mart_top_companies
fct_job_postings → mart_job_first_seen (incremental)
```

Dữ liệu skill demand đếm lần đầu quan sát, không đếm ngày đăng. Marts lương phân biệt tiền tệ và đơn vị. Xem [day-11-report.md](day-11-report.md) về giới hạn incremental.
