-- The sales table joins purchases to subscribers. A join can lose rows or double them.
-- So the number of purchases and the money in the sales table have to equal the purchases
-- they were built from. Fails only when they differ.

with from_mart as (

    select
        count(*)                            as purchases,
        coalesce(round(sum(total), 2), 0)   as total
    from {{ ref('kit__sales') }}

),

from_staging as (

    select
        count(*)                            as purchases,
        coalesce(round(sum(total), 2), 0)   as total
    from {{ ref('stg_kit__purchases') }}

)

select
    from_mart.purchases       as purchases_in_sales,
    from_staging.purchases    as purchases_in_staging,
    from_mart.total           as total_in_sales,
    from_staging.total        as total_in_staging
from from_mart
cross join from_staging
where from_mart.purchases != from_staging.purchases
   or from_mart.total != from_staging.total
