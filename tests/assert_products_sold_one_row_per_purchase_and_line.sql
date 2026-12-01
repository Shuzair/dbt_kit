-- The products table promises one row per product in a purchase, known by the purchase and
-- Kit's line id. Any purchase and line that appears more than once comes back and fails the
-- test: units counted from such rows would be counted twice.

select
    purchase_id,
    line_id,
    count(*) as row_count
from {{ ref('kit__products_sold') }}
group by 1, 2
having count(*) > 1
