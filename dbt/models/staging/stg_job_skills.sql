-- One row per (posting, skill): unnest the JSONB skills array and map aliases.
-- Keeping this as its own model is what lets later marts count skill demand
-- without parsing JSON again.
--
-- The alias seed (seeds/skill_aliases.csv) exists because the same skill is
-- spelled many ways in real postings: "js"/"JavaScript", "postgres"/"PostgreSQL",
-- "k8s"/"Kubernetes". Without it, a demand count splits one skill into five rows.
with source as (

    select * from {{ source('raw', 'job_postings') }}

),

unnested as (

    select
        source_id,
        trim(skill) as skill_raw
    from source,
        lateral jsonb_array_elements_text(coalesce(payload -> 'skills', '[]'::jsonb)) as skill

),

cleaned as (

    select
        source_id,
        skill_raw
    from unnested
    where skill_raw is not null
      and length(skill_raw) > 0

),

mapped as (

    select
        c.source_id,
        c.skill_raw,
        coalesce(a.canonical, c.skill_raw) as skill
    from cleaned as c
    left join {{ ref('skill_aliases') }} as a
        on lower(c.skill_raw) = lower(a.alias)

)

select distinct
    source_id,
    skill,
    skill_raw
from mapped
