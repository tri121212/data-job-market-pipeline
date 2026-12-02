{{ config(materialized='table') }}

select
    s.source_id,
    d.skill_key
from {{ ref('stg_job_skills') }} s
left join {{ ref('dim_skill') }} d on d.skill = s.skill
