{{ config(materialized='incremental', unique_key='id') }}

WITH src AS (
    SELECT *
    FROM {{ source('raw', 'events') }}
    WHERE event_date >= '{{ var("start_date") }}'
)

SELECT
    e.id,
    e.user_id,
    {{ dbt_utils.star(ref('stg_events'), except=['_loaded_at']) }}
FROM src AS e
{%- if is_incremental() %}
WHERE e.updated_at > (SELECT MAX(updated_at) FROM {{ this }})
{%- endif %}

{# quotes inside jinja must not close early: {{ ref('a}}b') }} #}
-- {{ ref('x') }} stays inside this SQL line comment
SELECT {{ ref('dim_users') }} AS users_ref;
