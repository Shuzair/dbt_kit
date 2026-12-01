# 5-opus-raw-tables

17 of 20 right. 33 queries, 0 of them with an error.

| Id | Question | Checked answer | Agent's answer | Verdict |
|---|---|---|---|---|
| K01 | How many subscribers has the account ever had? | 1866 | 1866 | right |
| K02 | How many active subscribers do we have today? | 1666 | 1666 | right |
| K03 | How many new subscribers signed up in October 2026? | 398 | 398 | right |
| K04 | Which form or page has brought in the most subscribers? | Demo newsletter page | Demo newsletter page | right |
| K05 | How many people unsubscribed in October 2026? | 28 | 28 | right |
| K06 | What was our net subscriber growth in the week from Monday 12 October to Sunday 18 October 2026? | 71 | 71 | right |
| K07 | What share of the people who signed up through the Demo newsletter page have unsubscribed? | 8.3 | 8.3 | right |
| K08 | How many active subscribers did we have at the end of September 2026? | 1302 | 1299 | different |
| K09 | How many subscribers bounced in October 2026? | 5 | CANNOT | different |
| K10 | What is the largest number of sign-ups we have had in a single day? | 47 | 47 | right |
| K11 | Which email had the highest open rate? | Demo issue 2 | Demo issue 2 | right |
| K12 | What is the open rate across all the emails we have sent? | 43.95 | 43.95 | right |
| K13 | What was the click rate of the email "Demo issue 7"? | 5.05 | 5.05 | right |
| K14 | What is our total revenue from sales? | 507.8 | 507.80 | right |
| K15 | How many different people have bought something? | 23 | 23 | right |
| K16 | How many of our purchases were made by someone who had bought before? | 6 | 6 | right |
| K17 | Buyers who signed up through which form or page have brought in the most revenue? | Demo free guide page | Demo free guide page | right |
| K18 | On average, how many days pass between someone subscribing and their first purchase? | 102.09 | 102.2 | different |
| K19 | What share of the people who subscribed since 1 September 2026 have bought something? | 1.5 | 1.5 | right |
| K20 | Which product has sold the most? | CANNOT | CANNOT | right |

## Where the answer was different

### K08  How many active subscribers did we have at the end of September 2026?

Checked answer: 1302. Agent's answer: 1299.

Agent's note: reconstructed from the 2026-10-31 snapshot: created before 2026-10-01 and either active now (1273) or cancelled with canceled_at in October (26). Inactive excluded. 33 bounced/complained created before Oct have no state-change date; assumed already not active at end Sept (would be up to 1332 otherwise). No historical snapshots exist

Queries it ran just before:

    select count(*) from demo_subscribers where created_at<'2026-10-01' and (state='active' or (state='cancelled' and canceled_at>='2026-10-01'))

### K09  How many subscribers bounced in October 2026?

Checked answer: 5. Agent's answer: CANNOT.

Agent's note: demo_subscribers only holds current state='bounced' (31) with no date of the bounce; canceled_at is null for all bounced; no event/history table. Only 1 bounced subscriber was created in Oct, but when anyone bounced is not recorded

Queries it ran just before:

    select id, created_at, source_name from demo_subscribers where state='bounced' order by created_at desc limit 5

### K18  On average, how many days pass between someone subscribing and their first purchase?

Checked answer: 102.09. Agent's answer: 102.2.

Agent's note: per buyer (23): first transaction_time minus subscriber created_at, elapsed days averaged = 102.18; calendar-date difference would give 102.13

Queries it ran just before:

    with f as (select subscriber_id, min(transaction_time::timestamptz) ft from demo_purchases group by 1) select count(*), round(avg(epoch(ft - s.created_at::timestamptz)/86400),3), min(epoch(ft - s.created_at::timestamptz)/86400), round(avg(date_diff('day', s.created_at::timestamptz::date, ft::date)),3) from f join demo_subscribers s on s.id=f.subscriber_id
