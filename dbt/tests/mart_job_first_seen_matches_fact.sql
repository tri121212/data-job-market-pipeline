(
    select source_id, first_seen_date_key, last_seen_at from {{ ref('fct_job_postings') }}
    except
    select source_id, first_seen_date_key, last_seen_at from {{ ref('mart_job_first_seen') }}
)
union all
(
    select source_id, first_seen_date_key, last_seen_at from {{ ref('mart_job_first_seen') }}
    except
    select source_id, first_seen_date_key, last_seen_at from {{ ref('fct_job_postings') }}
)
