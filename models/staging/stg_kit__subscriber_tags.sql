-- One row per subscriber and tag: which tags each subscriber carries today.

with source as (

    select * from {{ kit_raw('subscriber_tags') }}

)

select
    cast(subscriber_id as bigint)    as subscriber_id,
    cast(tag_id as bigint)           as tag_id,
    cast(_loaded_at as timestamp)    as loaded_at

from source
