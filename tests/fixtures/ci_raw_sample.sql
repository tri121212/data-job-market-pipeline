-- Sample rows for CI only: CI has no MinIO and no crawl, but dbt staging still
-- needs a raw zone. These payloads mirror the shape TopDev produces (JSON-LD ->
-- parsed dict) so the interesting rules stay under test:
--   * skill aliases:      PostgreSql/k8s/ReactJS/js -> PostgreSQL/Kubernetes/React/JavaScript
--   * location buckets:   "Hà Nội", "Hồ Chí Minh", "Tỉnh Bình Dương" -> "Tỉnh khác"
--   * level from title:   Senior / Junior / Fresher
--   * salary:             a range, a negotiable posting, an hourly USD rate
INSERT INTO raw.job_postings
    (source_id, source, dt, first_seen_dt, company_id, title, company, is_it_job, filter_reason, payload, crawled_at)
VALUES
    (
        'ci-1001', 'topdev', '2026-01-01', '2026-01-01', 'c-1',
        'Senior Backend Engineer (Java)', 'Acme Corp', true, 'it:skill:java',
        '{
            "title": "Senior Backend Engineer (Java)",
            "company": "Acme Corp",
            "company_id": "c-1",
            "url": "https://topdev.vn/detail-jobs/senior-backend-engineer-1001",
            "industry": "IT - Software",
            "location_region": "Hà Nội",
            "location_city": "Quận Cầu Giấy",
            "location_country": "VN",
            "posted_at": "2026-01-01",
            "valid_through": "2026-12-31",
            "salary_min": 20000000,
            "salary_max": 30000000,
            "currency": "VND",
            "salary_unit": "MONTH",
            "is_salary_negotiable": false,
            "skills": ["Java", "PostgreSql", "k8s", "REST API"]
        }'::jsonb,
        '2026-01-01T00:00:00+07:00'
    ),
    (
        'ci-1002', 'topdev', '2026-01-01', '2026-01-01', 'c-2',
        'Junior Frontend Developer', 'Beta Studio', true, 'it:skill:react',
        '{
            "title": "Junior Frontend Developer",
            "company": "Beta Studio",
            "company_id": "c-2",
            "url": "https://topdev.vn/detail-jobs/junior-frontend-developer-1002",
            "industry": "IT - Software",
            "location_region": "Hồ Chí Minh",
            "location_city": "Quận Bình Thạnh",
            "location_country": "VN",
            "posted_at": "2026-01-01",
            "valid_through": null,
            "salary_min": null,
            "salary_max": null,
            "currency": "VND",
            "salary_unit": null,
            "is_salary_negotiable": true,
            "skills": ["ReactJS", "js", "typescript"]
        }'::jsonb,
        '2026-01-01T00:00:00+07:00'
    ),
    (
        'ci-1003', 'topdev', '2026-01-01', '2026-01-01', 'c-3',
        'Fresher Backend Engineer (Golang)', 'Gamma Labs', true, 'it:skill:golang',
        '{
            "title": "Fresher Backend Engineer (Golang)",
            "company": "Gamma Labs",
            "company_id": "c-3",
            "url": "https://topdev.vn/detail-jobs/fresher-backend-engineer-1003",
            "industry": "IT - Software",
            "location_region": "Tỉnh Bình Dương",
            "location_city": "Thị xã Thuận An",
            "location_country": "VN",
            "posted_at": "2026-01-01",
            "valid_through": "2025-12-31",
            "salary_min": 15,
            "salary_max": null,
            "currency": "USD",
            "salary_unit": "HOUR",
            "is_salary_negotiable": false,
            "skills": ["Golang", "mysql"]
        }'::jsonb,
        '2026-01-01T00:00:00+07:00'
    )
ON CONFLICT (source_id) DO NOTHING;
