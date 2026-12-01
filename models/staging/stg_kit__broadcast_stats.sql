-- One row per broadcast with the numbers Kit reports for it.
-- Kit gives its rates as percentages (0 to 100). They keep that scale here and say so in
-- their names; the mart works its own rates out from the counts.

with source as (

    select * from {{ kit_raw('broadcast_stats') }}

)

select
    cast(broadcast_id as bigint)                as broadcast_id,
    cast(recipients as bigint)                  as recipients,
    cast(emails_opened as bigint)               as emails_opened,
    cast(total_clicks as bigint)                as total_clicks,
    cast(unsubscribes as bigint)                as unsubscribes,
    cast(open_rate as double)                   as open_rate_pct_reported,
    cast(click_rate as double)                  as click_rate_pct_reported,
    cast(unsubscribe_rate as double)            as unsubscribe_rate_pct_reported,
    cast(show_total_clicks as boolean)          as is_total_clicks_shown,
    cast(status as varchar)                     as stats_status,
    cast(progress as double)                    as progress,
    coalesce(cast(open_tracking_disabled as boolean), false)     as is_open_tracking_disabled,
    coalesce(cast(click_tracking_disabled as boolean), false)    as is_click_tracking_disabled,
    cast(_loaded_at as timestamp)               as loaded_at

from source
