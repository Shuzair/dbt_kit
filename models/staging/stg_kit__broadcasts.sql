-- One row per broadcast: an email written to go to many subscribers.
-- Drafts and scheduled emails are here too; `status` tells them apart.

with source as (

    select * from {{ kit_raw('broadcasts') }}

)

select
    cast(id as bigint)                 as broadcast_id,
    cast(publication_id as bigint)     as publication_id,
    cast(subject as varchar)           as subject,
    -- draft, scheduled, sending, completed or aborted
    cast(status as varchar)            as status,
    cast(public as boolean)            as is_public,
    cast(created_at as timestamp)      as created_at,
    cast(send_at as timestamp)         as send_at,
    cast(published_at as timestamp)    as published_at,
    cast(_loaded_at as timestamp)      as loaded_at

from source
