-- In the state history, a subscriber can be in only one state at a time.
-- Two checks, both returning the rows that break the rule:
--   1. a subscriber with more than one current row;
--   2. a period that ends before it starts.

select
    subscriber_id,
    'more than one current state' as problem
from {{ ref('kit__subscriber_state_history') }}
where is_current
group by 1
having count(*) > 1

union all

select
    subscriber_id,
    'period ends before it starts' as problem
from {{ ref('kit__subscriber_state_history') }}
where valid_to is not null
  and valid_to < valid_from
