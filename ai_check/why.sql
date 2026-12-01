-- K08  active subscribers by the history: in the last extract before 30 September | in the last extract of 30 September
select
    count(*) filter (valid_from < timestamp '2026-09-30' and (valid_to is null or valid_to >= timestamp '2026-09-30')),
    count(*) filter (valid_from < timestamp '2026-10-01' and (valid_to is null or valid_to >= timestamp '2026-10-01'))
from kit__subscriber_state_history
where state = 'active';

-- K08  the estimate from today's rows alone: created before October, and active now or unsubscribed in October or later
select count(*)
from stg_kit__subscribers
where created_at < timestamp '2026-10-01'
  and (state = 'active' or (state = 'cancelled' and canceled_at >= timestamp '2026-10-01'));

-- K08  in the history's count and not in the estimate: state today | day of the unsubscribe | subscribers
with by_history as (
    select subscriber_id
    from kit__subscriber_state_history
    where state = 'active' and valid_from < timestamp '2026-10-01'
      and (valid_to is null or valid_to >= timestamp '2026-10-01')
),
estimate as (
    select subscriber_id
    from stg_kit__subscribers
    where created_at < timestamp '2026-10-01'
      and (state = 'active' or (state = 'cancelled' and canceled_at >= timestamp '2026-10-01'))
)
select subscribers.state, cast(subscribers.canceled_at as date), count(*)
from by_history
join stg_kit__subscribers as subscribers using (subscriber_id)
where by_history.subscriber_id not in (select subscriber_id from estimate)
group by 1, 2
order by 1, 2;

-- K08  in the estimate and not in the history's count: state today | day they signed up | day the history first saw them | subscribers
with by_history as (
    select subscriber_id
    from kit__subscriber_state_history
    where state = 'active' and valid_from < timestamp '2026-10-01'
      and (valid_to is null or valid_to >= timestamp '2026-10-01')
),
estimate as (
    select subscriber_id
    from stg_kit__subscribers
    where created_at < timestamp '2026-10-01'
      and (state = 'active' or (state = 'cancelled' and canceled_at >= timestamp '2026-10-01'))
),
first_seen as (
    select subscriber_id, min(valid_from) as first_seen_at
    from kit__subscriber_state_history
    group by 1
)
select subscribers.state, cast(subscribers.created_at as date), cast(first_seen.first_seen_at as date), count(*)
from estimate
join stg_kit__subscribers as subscribers using (subscriber_id)
left join first_seen using (subscriber_id)
where estimate.subscriber_id not in (select subscriber_id from by_history)
group by 1, 2, 3
order by 1, 2, 3;

-- K09  subscribers who are bounced today | of them, the ones the history saw become bounced in October
select
    (select count(*) from stg_kit__subscribers where state = 'bounced'),
    (select count(*) from kit__subscriber_state_history
     where state = 'bounced' and valid_from >= timestamp '2026-10-01' and valid_from < timestamp '2026-11-01');

-- K18  days from subscribing to the first purchase, averaged: whole UTC days | elapsed time | buyers
with first_purchase as (
    select subscriber_id, min(purchased_at) as first_purchased_at
    from stg_kit__purchases
    group by 1
)
select
    round(avg(date_diff('day', subscribers.created_date, cast(first_purchase.first_purchased_at as date))), 2),
    round(avg(epoch(first_purchase.first_purchased_at - subscribers.created_at) / 86400.0), 2),
    count(*)
from first_purchase
join stg_kit__subscribers as subscribers using (subscriber_id);

-- K20  per product, paid purchases: product | units | value at the product's price | discount on its purchases | paid for its purchases
-- K20  the last two are exact per product only because every purchase in the demo holds one product
select
    products.product_name,
    sum(products.quantity),
    sum(products.list_amount),
    sum(sales.discount),
    sum(sales.total)
from kit__products_sold as products
join kit__sales as sales using (purchase_id)
where products.is_paid
group by 1
order by 2 desc;
