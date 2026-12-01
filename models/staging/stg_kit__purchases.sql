-- One row per purchase.
-- Kit gives purchases only through OAuth. With an API key the raw table is empty, so this
-- model has rows only on the demo data until OAuth is added. The column list follows Kit's
-- documentation; it has not been run against real purchases yet.

with source as (

    select * from {{ kit_raw('purchases') }}

)

select
    cast(id as bigint)                       as purchase_id,
    cast(subscriber_id as bigint)            as subscriber_id,
    cast(status as varchar)                  as status,
    cast(source as varchar)                  as purchase_source,
    cast(currency as varchar)                as currency,
    cast(transaction_time as timestamp)      as purchased_at,
    -- Money is kept as a decimal, so that sums come out exact to the cent.
    cast(subtotal as decimal(18, 2))         as subtotal,
    cast(discount as decimal(18, 2))         as discount,
    cast(tax as decimal(18, 2))              as tax,
    cast(total as decimal(18, 2))            as total,
    cast(_loaded_at as timestamp)            as loaded_at

from source
