-- Staging: flatten the JSONB payload into typed, queryable columns.
--
-- Rules of this layer:
--   * one row per posting (grain is preserved from raw)
--   * only renaming, casting and light derivation — no business aggregation
--   * no joins, so it stays cheap to rebuild
with source as (

    select * from {{ source('raw', 'job_postings') }}

),

flattened as (

    select
        source_id,
        source,
        dt,
        first_seen_dt,
        company_id,
        payload ->> 'title'                       as title,
        payload ->> 'company'                     as company,
        payload ->> 'url'                         as url,
        payload ->> 'industry'                    as industry,
        payload ->> 'location_region'             as location_region,
        payload ->> 'location_city'               as location_city,
        payload ->> 'location_country'            as location_country,
        (payload ->> 'posted_at')::date           as posted_at,
        (payload ->> 'valid_through')::date       as valid_through,
        (payload ->> 'salary_min')::bigint        as salary_min,
        (payload ->> 'salary_max')::bigint        as salary_max,
        payload ->> 'currency'                    as currency,
        payload ->> 'salary_unit'                 as salary_unit,
        (payload ->> 'is_salary_negotiable')::boolean as is_salary_negotiable,
        payload -> 'skills'                       as skills,
        filter_reason,
        crawled_at,
        first_seen_at,
        last_seen_at
    from source

),

derived as (

    select
        *,
        -- a posting is active while it has no deadline or the deadline is today/future
        case
            when valid_through is null then true
            when valid_through >= current_date then true
            else false
        end as is_active,
        -- midpoint only when both bounds exist and make sense
        case
            when salary_min is not null and salary_max is not null and salary_max >= salary_min
                then (salary_min + salary_max) / 2
        end as salary_mid,
        -- location: the source gives a region ("Hà Nội") plus a district-level
        -- city ("Quận Cầu Giấy"). Three buckets are enough for analysis; anything
        -- outside the two big cities stays as "Tỉnh khác" instead of being dropped.
        case
            when location_city ilike '%remote%' or location_region ilike '%remote%' then 'Remote'
            when location_region = 'Hà Nội' then 'Hà Nội'
            when location_region = 'Hồ Chí Minh' then 'Hồ Chí Minh'
            when location_region is null then 'Unknown'
            else 'Tỉnh khác'
        end as location,
        -- level: the source has no level field, so it is read from the title.
        -- The highest seniority mentioned wins, because postings often offer
        -- several slots: "(Middle, Senior) Backend Engineer" -> Senior.
        case
            when title ~* '(senior|principal|lead|trưởng nhóm)' then 'Senior'
            when title ~* '(middle|mid[- ]level)' then 'Mid'
            when title ~* '(junior|jr\.)' then 'Junior'
            when title ~* 'fresher' then 'Fresher'
            when title ~* '(intern|thực tập|trainee)' then 'Intern'
            else 'Unknown'
        end as level
    from flattened

)

select * from derived
