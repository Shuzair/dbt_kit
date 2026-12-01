-- Sales.
-- One row per purchase, with the sign-up source of the subscriber who bought.
-- It answers: what was sold and when, and which form or page the buyers came from.

with purchases as (

    select * from {{ ref('stg_kit__purchases') }}

),

subscribers as (

    select * from {{ ref('stg_kit__subscribers') }}

),

-- Number each subscriber's purchases in the order they happened: 1 is the first.
numbered as (

    select
        purchases.*,
        case
            when subscriber_id is not null
                then row_number() over (partition by subscriber_id order by purchased_at, purchase_id)
        end as purchase_number
    from purchases

)

select
    numbered.purchase_id,
    numbered.subscriber_id,
    numbered.purchased_at,
    cast(numbered.purchased_at as date)                 as purchased_date,
    numbered.status,
    numbered.status = 'paid'                            as is_paid,
    numbered.currency,

    -- Amounts in the purchase's own currency. total is what the buyer paid.
    numbered.subtotal,
    numbered.discount,
    numbered.tax,
    numbered.total,

    numbered.purchase_number,
    numbered.purchase_number = 1                        as is_first_purchase,

    -- The buyer's sign-up source, so sales can be read next to subscriber growth.
    coalesce(subscribers.signup_source_type, 'unknown') as signup_source_type,
    coalesce(subscribers.signup_source_name, 'unknown') as signup_source_name,
    subscribers.created_at                              as subscribed_at,
    datediff(
        'day',
        cast(subscribers.created_at as date),
        cast(numbered.purchased_at as date)
    )                                                   as days_from_signup_to_purchase

from numbered
left join subscribers
    on subscribers.subscriber_id = numbered.subscriber_id
