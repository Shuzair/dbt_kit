-- One row per tag.

with source as (

    select * from {{ kit_raw('tags') }}

)

select
    cast(id as bigint)               as tag_id,
    cast(name as varchar)            as tag_name,
    cast(created_at as timestamp)    as created_at,
    cast(_loaded_at as timestamp)    as loaded_at

from source
