-- The products table joins each product to its purchase. A join can lose rows or double them.
-- So the rows, the units and the value at the products' prices have to equal the products
-- the table was built from. Fails only when they differ.

with from_mart as (

    select
        count(*)                                            as product_rows,
        coalesce(sum(quantity), 0)                          as units,
        coalesce(round(sum(list_amount), 2), 0)             as list_amount
    from {{ ref('kit__products_sold') }}

),

from_staging as (

    select
        count(*)                                            as product_rows,
        coalesce(sum(quantity), 0)                          as units,
        coalesce(round(sum(quantity * unit_price), 2), 0)   as list_amount
    from {{ ref('stg_kit__purchase_products') }}

)

select
    from_mart.product_rows       as rows_in_products_sold,
    from_staging.product_rows    as rows_in_staging,
    from_mart.units              as units_in_products_sold,
    from_staging.units           as units_in_staging,
    from_mart.list_amount        as list_amount_in_products_sold,
    from_staging.list_amount     as list_amount_in_staging
from from_mart
cross join from_staging
where from_mart.product_rows != from_staging.product_rows
   or from_mart.units != from_staging.units
   or from_mart.list_amount != from_staging.list_amount
