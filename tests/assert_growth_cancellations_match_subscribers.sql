-- cancelled_subscribers summed over the growth table has to equal the number of
-- subscribers that carry a cancellation time. Fails only when the two differ.

with from_mart as (

    select coalesce(sum(cancelled_subscribers), 0) as cancelled from {{ ref('kit__subscriber_growth') }}

),

from_staging as (

    select count(*) as cancelled
    from {{ ref('stg_kit__subscribers') }}
    where canceled_at is not null

)

select
    from_mart.cancelled       as in_growth_table,
    from_staging.cancelled    as in_subscribers
from from_mart
cross join from_staging
where from_mart.cancelled != from_staging.cancelled
