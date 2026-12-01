-- Subscriber growth by sign-up source.
-- One row per day and sign-up source on which someone signed up or unsubscribed.
-- A day on which nothing happened for a source has no row.

with subscribers as (

    select * from {{ ref('stg_kit__subscribers') }}

),

-- Each subscriber counts once, on the day they were created.
signups as (

    select
        created_date            as date_day,
        signup_source_type,
        signup_source_name,
        count(*)                as new_subscribers,
        0                       as cancelled_subscribers
    from subscribers
    group by 1, 2, 3

),

-- Each subscriber who has unsubscribed counts once, on the day they did.
-- They stay with the source they signed up through, so a source's losses sit beside its gains.
cancellations as (

    select
        cast(canceled_at as date)    as date_day,
        signup_source_type,
        signup_source_name,
        0                            as new_subscribers,
        count(*)                     as cancelled_subscribers
    from subscribers
    where canceled_at is not null
    group by 1, 2, 3

),

both_kinds as (

    select * from signups
    union all
    select * from cancellations

)

select
    date_day,
    signup_source_type,
    signup_source_name,
    cast(sum(new_subscribers) as bigint)                                 as new_subscribers,
    cast(sum(cancelled_subscribers) as bigint)                           as cancelled_subscribers,
    cast(sum(new_subscribers) - sum(cancelled_subscribers) as bigint)    as net_growth

from both_kinds
group by 1, 2, 3
