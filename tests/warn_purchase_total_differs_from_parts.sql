-- A purchase's total should be its subtotal, less the discount, plus the tax.
-- That rule is read from the one example in Kit's documentation and has not been checked
-- against real purchases, so a purchase that breaks it gives a warning, not a failure.

{{ config(severity='warn') }}

select
    purchase_id,
    subtotal,
    discount,
    tax,
    total
from {{ ref('kit__sales') }}
where abs(total - (subtotal - discount + tax)) > 0.005
