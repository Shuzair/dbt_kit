-- A check against a number someone else worked out.
-- The open rate here is emails_opened / recipients. Kit reports its own open rate. When the
-- two differ by more than half a percentage point, Kit is counting in a way this model does
-- not know about, and the email is listed. This warns and does not fail, because the
-- difference is something to look into, not proof of an error.

{{ config(severity='warn') }}

select
    broadcast_id,
    recipients,
    emails_opened,
    round(open_rate * 100, 2)    as open_rate_pct_here,
    open_rate_pct_reported
from {{ ref('kit__email_performance') }}
where open_rate is not null
  and open_rate_pct_reported is not null
  and abs(open_rate * 100 - open_rate_pct_reported) > 0.5
