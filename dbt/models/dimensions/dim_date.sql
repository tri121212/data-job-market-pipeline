{{ config(materialized='table') }}

with bounds as (
    select
        least(coalesce(min(first_seen_dt), current_date), coalesce(min(posted_at), current_date),
              coalesce(min(valid_through), current_date)) as first_date,
        greatest(current_date, coalesce(max(first_seen_dt), current_date),
                 coalesce(max(posted_at), current_date), coalesce(max(valid_through), current_date)) as last_date
    from {{ ref('stg_job_postings') }}
), dates as (
    select generated_day::date as date_day
    from bounds,
        lateral generate_series(first_date::timestamp, last_date::timestamp, interval '1 day') as generated_day
)
select
    date_day as date_key,
    extract(year from date_day)::integer as year,
    extract(quarter from date_day)::integer as quarter,
    extract(month from date_day)::integer as month,
    extract(day from date_day)::integer as day_of_month,
    extract(isodow from date_day)::integer as day_of_week
from dates
