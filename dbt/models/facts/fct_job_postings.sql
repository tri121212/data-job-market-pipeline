{{ config(materialized='table') }}

select
    p.source_id,
    p.source,
    c.company_key,
    l.location_key,
    p.first_seen_dt as first_seen_date_key,
    p.posted_at as posted_date_key,
    p.valid_through as valid_through_date_key,
    p.title,
    p.url,
    p.level,
    p.is_active,
    p.salary_min,
    p.salary_max,
    p.salary_mid,
    p.currency,
    p.salary_unit,
    p.is_salary_negotiable,
    p.last_seen_at
from {{ ref('stg_job_postings') }} p
left join {{ ref('dim_company') }} c
    on c.source = p.source
    and coalesce(c.company_id, 'name:' || lower(trim(c.company)))
        = coalesce(nullif(trim(p.company_id), ''), 'name:' || lower(trim(p.company)))
left join {{ ref('dim_location') }} l on l.location = p.location
