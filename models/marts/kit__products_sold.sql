-- Products sold.
-- One row per product in a purchase, with the day of the purchase and the sign-up source
-- of the buyer. It answers: which products sell, how many, and what they are worth at
-- their price.

with products as (

    select * from {{ ref('stg_kit__purchase_products') }}

),

-- The purchase each product was bought in. kit__sales has one row per purchase, so this
-- join cannot turn one product into two rows.
sales as (

    select * from {{ ref('kit__sales') }}

)

select
    products.purchase_id,
    products.line_id,
    products.product_id,
    products.product_name,
    products.sku,

    products.quantity,
    products.unit_price,
    -- What this line is worth at the product's price. The purchase's discount and tax are
    -- not in it: Kit gives those for the whole purchase, not for each product.
    cast(products.quantity * products.unit_price as decimal(18, 2)) as list_amount,

    sales.purchased_at,
    sales.purchased_date,
    sales.is_paid,
    sales.currency,

    sales.subscriber_id,
    sales.signup_source_type,
    sales.signup_source_name

from products
left join sales
    on sales.purchase_id = products.purchase_id
