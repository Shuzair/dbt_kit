-- The products of a purchase, each at its price, should add up to the purchase's subtotal.
-- That rule rests on one example in Kit's documentation, the one that creates a purchase,
-- where three products add up to the subtotal. In the examples that list purchases they do
-- not add up. So a purchase that breaks the rule gives a warning, not a failure. A purchase
-- with no products at all is not looked at here.

{{ config(severity='warn') }}

with products as (

    select
        purchase_id,
        sum(list_amount) as products_amount
    from {{ ref('kit__products_sold') }}
    group by 1

)

select
    sales.purchase_id,
    sales.subtotal,
    products.products_amount
from {{ ref('kit__sales') }} as sales
inner join products
    on products.purchase_id = sales.purchase_id
where abs(sales.subtotal - products.products_amount) > 0.005
