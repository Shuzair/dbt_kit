-- The parts must add up to the whole.
-- new_subscribers summed over the growth table has to equal the number of subscribers.
-- A row comes back, and the test fails, only when the two differ.

with from_mart as (

    select coalesce(sum(new_subscribers), 0) as subscribers from {{ ref('kit__subscriber_growth') }}

),

from_staging as (

    select count(*) as subscribers from {{ ref('stg_kit__subscribers') }}

)

select
    from_mart.subscribers       as in_growth_table,
    from_staging.subscribers    as in_subscribers
from from_mart
cross join from_staging
where from_mart.subscribers != from_staging.subscribers
