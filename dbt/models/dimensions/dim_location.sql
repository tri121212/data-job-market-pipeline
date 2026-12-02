{{ config(materialized='table') }}

select
    {{ dbt_utils.generate_surrogate_key(['location']) }} as location_key,
    location
from {{ ref('stg_job_postings') }}
group by location
