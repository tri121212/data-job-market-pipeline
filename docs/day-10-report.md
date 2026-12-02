# Báo cáo ngày 10 — Facts

Ngày 02/12/2026: xây hai fact trong `analytics_marts`. `fct_job_postings` có grain một dòng mỗi posting, với khóa công ty, địa điểm và ngày; `fct_job_skills` có grain một dòng mỗi cặp posting–skill. Các khóa bắt buộc, uniqueness và relationships đều có dbt test. `posted_date_key` và `valid_through_date_key` có thể null khi nguồn thiếu.

```text
make test: 74 passed, 1 skipped (test PostgreSQL cần TEST_POSTGRES_DSN)
make lint: All checks passed!
dbt build: PASS=56 WARN=0 ERROR=0 SKIP=0 TOTAL=56
PostgreSQL: fact_jobs=104, staging_jobs=104, fact_skills=337, staging_skills=337
missing_company=0, missing_location=0, missing_first_seen=0
```

Dimension ngày mở rộng về ngày hết hạn sớm nhất nếu có; không thay đổi dữ liệu raw. Số liệu là ảnh chụp khi kiểm tra.

```text
dim_company ─┐
dim_location ├── fct_job_postings ── fct_job_skills ── dim_skill
dim_date ────┘
```
