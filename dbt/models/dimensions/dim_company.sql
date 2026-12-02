{{ config(materialized='table') }}

with companies as (
    select
        source,
        nullif(trim(company_id), '') as company_id,
        trim(company) as company,
        last_seen_at,
        source_id
    from {{ ref('stg_job_postings') }}
), ranked as (
    select
        {{ dbt_utils.generate_surrogate_key(['source', "coalesce(company_id, 'name:' || lower(company))"]) }} as company_key,
        source,
        company_id,
        company,
        row_number() over (
            partition by source, coalesce(company_id, 'name:' || lower(company))
            order by last_seen_at desc, source_id desc
        ) as row_num
    from companies
)
select company_key, source, company_id, company
from ranked
where row_num = 1
