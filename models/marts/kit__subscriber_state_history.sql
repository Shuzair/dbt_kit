-- Subscriber state history: the snapshot with plain column names.
-- One row per subscriber per period in one state.

with snapshot as (

    select * from {{ ref('snap_kit__subscribers') }}

)

select
    subscriber_id,
    state,
    signup_source_type,
    signup_source_name,

    -- The run that first saw this state, and the run that first saw the next one.
    cast(dbt_valid_from as timestamp)    as valid_from,
    cast(dbt_valid_to as timestamp)      as valid_to,
    dbt_valid_to is null                 as is_current

from snapshot
