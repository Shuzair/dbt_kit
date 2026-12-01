-- The history has to end where the subscriber list is today.
-- Every subscriber in the list needs a current row in the history, and that row has to hold
-- the state the list holds. A row comes back, and the test fails, for a subscriber who has
-- no current row or whose current row is in another state.

select
    subscribers.subscriber_id,
    subscribers.state    as state_in_the_list,
    history.state        as state_in_the_history
from {{ ref('stg_kit__subscribers') }} as subscribers
left join {{ ref('kit__subscriber_state_history') }} as history
    on history.subscriber_id = subscribers.subscriber_id
    and history.is_current
where history.subscriber_id is null
   or history.state != subscribers.state
