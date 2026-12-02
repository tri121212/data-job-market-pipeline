{{ config(materialized='table') }}

select
    s.skill_key,
    s.skill,
    count(*) filter (where p.first_seen_date_key between current_date - 6 and current_date) as jobs_first_seen_7d,
    count(*) filter (where p.first_seen_date_key between current_date - 29 and current_date) as jobs_first_seen_30d
from {{ ref('fct_job_skills') }} fs
join {{ ref('fct_job_postings') }} p on p.source_id = fs.source_id
join {{ ref('dim_skill') }} s on s.skill_key = fs.skill_key
group by s.skill_key, s.skill
