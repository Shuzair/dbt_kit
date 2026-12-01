-- The growth table promises one row per day and sign-up source.
-- Any day and source that appears more than once comes back and fails the test.

select
    date_day,
    signup_source_type,
    signup_source_name,
    count(*) as row_count
from {{ ref('kit__subscriber_growth') }}
group by 1, 2, 3
having count(*) > 1
