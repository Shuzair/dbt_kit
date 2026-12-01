-- A rate worked out here is a fraction. More opens or unsubscribes than recipients
-- would mean the counts are wrong, so any such email comes back and fails the test.

select
    broadcast_id,
    recipients,
    emails_opened,
    unsubscribes,
    open_rate,
    unsubscribe_rate
from {{ ref('kit__email_performance') }}
where open_rate < 0
   or open_rate > 1
   or unsubscribe_rate < 0
   or unsubscribe_rate > 1
