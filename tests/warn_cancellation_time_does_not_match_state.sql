-- An unsubscribe is counted in the growth table only where the cancellation time is filled,
-- and the extractor asks Kit for that time for cancelled subscribers only. So:
--   a cancelled subscriber without a time is an unsubscribe the growth table cannot see;
--   a time on a subscriber in another state is an unsubscribe it should not count.
-- Either gives a warning, not a failure: it says something about what Kit sent, not about
-- the models. If every cancelled subscriber comes back here, the times have stopped arriving.

{{ config(severity='warn') }}

select
    subscriber_id,
    state,
    canceled_at
from {{ ref('stg_kit__subscribers') }}
where (state = 'cancelled' and canceled_at is null)
   or (state != 'cancelled' and canceled_at is not null)
