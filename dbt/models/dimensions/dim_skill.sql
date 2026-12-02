{{ config(materialized='table') }}

select
    {{ dbt_utils.generate_surrogate_key(['skill']) }} as skill_key,
    skill
from {{ ref('stg_job_skills') }}
group by skill
