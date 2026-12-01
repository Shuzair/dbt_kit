-- One row per sign-up form or landing page, archived ones included.

with source as (

    select * from {{ kit_raw('forms') }}

)

select
    cast(id as bigint)               as form_id,
    cast(name as varchar)            as form_name,
    -- Kit calls a form placed on another site "embed" and a landing page "hosted".
    cast(type as varchar)            as form_type,
    cast(format as varchar)          as form_format,
    cast(archived as boolean)        as is_archived,
    cast(created_at as timestamp)    as created_at,
    cast(_loaded_at as timestamp)    as loaded_at

from source
