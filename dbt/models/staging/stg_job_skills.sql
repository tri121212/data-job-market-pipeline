-- One row per (posting, skill): unnest the JSONB skills array.
-- Keeping this as its own model is what lets later marts count skill demand
-- without parsing JSON again.
with source as (

    select * from {{ source('raw', 'job_postings') }}

),

unnested as (

    select
        source_id,
        trim(skill) as skill
    from source,
        lateral jsonb_array_elements_text(coalesce(payload -> 'skills', '[]'::jsonb)) as skill

),

cleaned as (

    select distinct
        source_id,
        skill
    from unnested
    where skill is not null
      and length(trim(skill)) > 0

)

select * from cleaned
