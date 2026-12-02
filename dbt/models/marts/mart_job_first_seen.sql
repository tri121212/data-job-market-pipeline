{{ config(materialized='incremental', unique_key='source_id', incremental_strategy='delete+insert') }}

select source_id, first_seen_date_key, last_seen_at
from {{ ref('fct_job_postings') }}
{% if is_incremental() %}
where last_seen_at >= (select coalesce(max(last_seen_at), '1900-01-01'::timestamptz) from {{ this }})
{% endif %}
