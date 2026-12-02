{{ config(materialized='table') }}

select
    c.company_key,
    c.company,
    count(distinct p.source_id) as job_count,
    count(distinct fs.skill_key) as distinct_skill_count
from {{ ref('dim_company') }} c
join {{ ref('fct_job_postings') }} p on p.company_key = c.company_key
left join {{ ref('fct_job_skills') }} fs on fs.source_id = p.source_id
group by c.company_key, c.company
