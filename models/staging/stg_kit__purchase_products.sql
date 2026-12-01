-- One row per product in a purchase.
-- Kit sends the products inside each purchase, and the extractor writes them out as a table
-- of their own. Like purchases they come only through OAuth, so this model has rows only on
-- the demo data until OAuth is added. The column list follows Kit's documentation; it has
-- not been run against real purchases yet.

with source as (

    select * from {{ kit_raw('purchase_products') }}

)

select
    cast(purchase_id as bigint)              as purchase_id,
    -- Kit's short names are spelled out: lid is the line, pid is the product.
    cast(lid as varchar)                     as line_id,
    cast(pid as varchar)                     as product_id,
    cast(name as varchar)                    as product_name,
    cast(sku as varchar)                     as sku,
    cast(quantity as bigint)                 as quantity,
    -- Money is kept as a decimal, so that sums come out exact to the cent.
    cast(unit_price as decimal(18, 2))       as unit_price,
    cast(_loaded_at as timestamp)            as loaded_at

from source
