{{ config(materialized='table') }}

select
    s.skill_key,
    s.skill,
    p.currency,
    p.salary_unit,
    count(*) as jobs_with_salary,
    min(p.salary_mid) as min_salary_mid,
    percentile_cont(0.5) within group (order by p.salary_mid) as median_salary_mid,
    max(p.salary_mid) as max_salary_mid
from {{ ref('fct_job_skills') }} fs
join {{ ref('fct_job_postings') }} p on p.source_id = fs.source_id
join {{ ref('dim_skill') }} s on s.skill_key = fs.skill_key
where p.salary_mid is not null and p.currency is not null and p.salary_unit is not null
group by s.skill_key, s.skill, p.currency, p.salary_unit
