-- One row per subscriber, as Kit shows them today.
-- This model only renames columns, fixes types and fills in a missing sign-up source.
-- No name and no email address is held: a subscriber is known by Kit's id.

with source as (

    select * from {{ kit_raw('subscribers') }}

),

renamed as (

    select
        cast(id as bigint)                                    as subscriber_id,
        cast(state as varchar)                                as state,

        -- Kit sends times as text in UTC, such as 2026-11-30T09:15:00Z.
        cast(created_at as timestamp)                         as created_at,
        cast(cast(created_at as timestamp) as date)           as created_date,
        cast(canceled_at as timestamp)                        as canceled_at,

        -- Where the subscriber signed up. Kit leaves this empty for some subscribers.
        coalesce(cast(source_type as varchar), 'unknown')     as signup_source_type,
        coalesce(cast(source_name as varchar), 'unknown')     as signup_source_name,
        cast(source_mechanism as varchar)                     as signup_source_mechanism,
        cast(referrer_host as varchar)                        as referrer_host,
        cast(utm_source as varchar)                           as utm_source,
        cast(utm_medium as varchar)                           as utm_medium,
        cast(utm_campaign as varchar)                         as utm_campaign,

        cast(_loaded_at as timestamp)                         as loaded_at

    from source

)

select * from renamed
