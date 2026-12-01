-- Email performance.
-- One row per broadcast that was sent or is being sent. Drafts, scheduled and aborted
-- broadcasts are left out, because nobody received them.

with broadcasts as (

    select * from {{ ref('stg_kit__broadcasts') }}

),

stats as (

    select * from {{ ref('stg_kit__broadcast_stats') }}

)

select
    broadcasts.broadcast_id,
    broadcasts.subject,
    broadcasts.status,
    broadcasts.send_at                              as sent_at,
    cast(broadcasts.send_at as date)                as sent_date,

    -- False when Kit gave no stats for this broadcast; every number below is then empty.
    stats.broadcast_id is not null                  as has_stats,

    stats.recipients,
    stats.emails_opened,
    stats.total_clicks,
    stats.unsubscribes,

    -- Rates are worked out here from the counts, as fractions from 0 to 1.
    -- Empty when nobody received the email, or when opens were not tracked.
    case
        when stats.recipients > 0 and not stats.is_open_tracking_disabled
            then stats.emails_opened * 1.0 / stats.recipients
    end                                             as open_rate,
    case
        when stats.recipients > 0
            then stats.unsubscribes * 1.0 / stats.recipients
    end                                             as unsubscribe_rate,

    -- Kit's own rates, as percentages from 0 to 100. The stats Kit gives for a broadcast do
    -- not include the number of people who clicked, so the click rate cannot be worked out
    -- here and only Kit's is shown.
    stats.open_rate_pct_reported,
    stats.click_rate_pct_reported,
    stats.unsubscribe_rate_pct_reported,

    stats.is_open_tracking_disabled,
    stats.is_click_tracking_disabled

from broadcasts
left join stats
    on stats.broadcast_id = broadcasts.broadcast_id
where broadcasts.status in ('completed', 'sending')
