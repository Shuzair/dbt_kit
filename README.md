# dbt_kit

A small dbt project that turns a [Kit](https://kit.com) creator account into clean, tested tables:
who subscribed and where they signed up, how each email did, what was sold, and how each
subscriber's state changed over time.

It reads the account through Kit's API v4, loads it into a local DuckDB file, and builds the
tables with dbt. It comes with made-up demo data, so you can run it without a Kit account.

## What you get

| Table | One row is | Use it for |
|---|---|---|
| `kit__subscriber_growth` | one day and sign-up source | new subscribers, unsubscribes and net growth, by form or page |
| `kit__email_performance` | one email that was sent | recipients, opens, clicks, unsubscribes and their rates |
| `kit__sales` | one purchase | revenue, first-time and repeat buyers, and which form or page the buyers came from |
| `kit__products_sold` | one product in one purchase | which products sell and how many, and which form or page their buyers came from |
| `kit__subscriber_state_history` | one subscriber during one period in one state | when subscribers became cancelled, bounced and so on |

Behind them are eight staging models, one per thing the API returns (subscribers, tags,
subscriber tags, forms, broadcasts, broadcast stats, purchases, the products in a purchase).
Every model and every column is described in the `.yml` file beside it, including how each
number is counted.

## Why there is a snapshot

Kit's API shows an account as it is today. It gives the day a subscriber signed up and the day
they unsubscribed, but not when someone bounced or complained, and nothing about yesterday.

So the project keeps its own history. Each run compares every subscriber's state with the last
state it saw. When it has changed, the old row is closed and a new one is added. Run it once a
day and you get a history the API cannot give you.

Three limits follow, and the model's description states them too:

- History starts on the day of the first run.
- A change is dated by the extract that first showed it, so with one extract a day it is right
  to within a day.
- Two changes between two extracts are seen as one, and a change that is undone before the
  next extract is not seen at all.

## Try it on the demo data

You need Python (3.12 was used to build this; a fresh install was also run on 3.14).

```
python -m venv .venv
.venv\Scripts\activate          # macOS and Linux: source .venv/bin/activate
pip install -r requirements.txt
dbt build
```

`dbt build` loads the demo data, builds every model and runs every test. The result is in
`kit_demo.duckdb`.

The demo data is a pretend newsletter followed for 60 days. It starts with 1,200 subscribers,
666 more sign up through 3 forms, an email goes out every Tuesday (9 in all), people
unsubscribe or bounce after them, and 29 purchases are made, each of one of 3 products. Every
row is made up by `scripts/make_demo_data.py`; no real account was read.

The story is built on the averages Kit publishes for its creators: an open rate of 44%, a
click rate of 3.7%, an unsubscribe rate of 0.5% per email, a spam report rate of 0.01% and a
delivery rate of 99.8% ([Kit's email marketing statistics](https://kit.com/resources/blog/email-marketing-stats),
as updated on 24 July 2024). How many people sign up, how many buy and what the products cost
are assumptions. Both lists are at the top of the script.

`dbt build` loads the last of those 60 days, so the state history has one row per subscriber.
To see the history a daily run would have built, play all 60 days through the snapshot:

```
python scripts/replay_demo.py
```

It takes a few minutes. Afterwards `kit__subscriber_state_history` holds 1,936 periods,
70 of them closed by a change of state, each dated to the morning the change was first seen.
The 1,200 subscribers the account already had show the limit of this kind of history: it
starts on the day of the first run, and what a subscriber's state was before that is not known.

## Use it on your own account

1. Create a v4 API key in your Kit account.
2. Put it in a file named `.env` in this folder: `KIT_API_KEY=your-key`. The file is ignored by git.
3. Run:

```
python extract/kit_extract.py
dbt build --target live
```

The first command prints how many rows it read from each part of the API. The second builds
the same models in `kit.duckdb`. Demo data and real data live in two separate files and never mix.

To keep the history, run those two commands once a day. `dbt source freshness --target live`
warns when the last extract is more than 36 hours old.

A subscriber who is missing from a load has their history closed by the next `dbt build`. So
when Kit returns under half the subscribers of the last run, the extractor stops and loads
nothing. If the list really is that much shorter, `--accept-fewer` loads it.

## What is not stored

The extractor drops names, email addresses, locations and custom fields before anything is
written to disk. A subscriber is known by Kit's id and nothing else. From the page a subscriber
came from, only the site is kept (`t.co`), never the full address. A referrer that is not
plainly a site, such as one with a user name or an email address in it, is dropped whole.

UTM values are kept as they were written in the link, so a name put into a link would be
stored. One that holds an @ is dropped, because it could be an email address.

## What it cannot do yet

- **Purchases from a real account.** Kit gives purchases only through OAuth; an API key is
  refused. Everything built on purchases (the two staging models, `kit__sales` and
  `kit__products_sold`) follows Kit's documentation and has rows on the demo data only.
- **Revenue for each product.** Kit gives the discount and the tax for a whole purchase, not
  for each product. `kit__products_sold` holds what each product is worth at its price
  (`list_amount`) and does not divide the discount or the tax between the products of a
  purchase. They could be divided in proportion to the prices. That was left out because it
  would be a rule of this package and not a number Kit holds. On the demo data the products
  add up to 521.00 at their prices and the revenue is 507.80. The 13.20 between them is
  discounts.
- **Email stats on every plan.** Kit's changelog says the list of broadcast stats needs a paid
  plan. When Kit refuses it, the extractor asks for each email's stats one at a time. If that
  is refused too, `kit__email_performance` still lists the emails, with `has_stats` false and
  the numbers empty.
- **Click rate.** The stats Kit gives for a broadcast hold a click rate but not how many
  people clicked, so the click rate shown is Kit's own. The open rate and unsubscribe rate are
  worked out here from the counts.
- **Clicks on each link.** Kit's API also has a list of the clicks on each link in a
  broadcast. The extractor does not read it, so the tables hold one click count for each
  email.
- **Days are UTC days.** Kit's dashboard uses the account's time zone, so a sign-up close to
  midnight can fall on a different day there.

The table `raw.extract_log` holds what Kit answered to each question in the latest run. Look
there first when a table is empty.

## Tests

`dbt build` runs 65 tests. Most check the basics: ids are unique, states are ones Kit
documents, links between tables hold. A few check the numbers:

- New subscribers summed over the growth table must equal the number of subscribers.
- Unsubscribes summed over the growth table must equal the subscribers that carry an
  unsubscribe time.
- A cancelled subscriber without an unsubscribe time, or a time on a subscriber in another
  state, gives a warning.
- The purchases and the money in the sales table must equal the purchases they were built from.
- A subscriber can have only one current state, and it must be the state the subscriber list
  holds today.
- The open rate worked out here is compared with the one Kit reports. A difference of more
  than half a percentage point gives a warning.
- A purchase whose total is not its subtotal, less the discount, plus the tax gives a warning.
- The rows, the units and the value in the products table must equal the products they were
  built from, and a purchase and line can appear only once.
- A purchase whose products, each at its price, do not add up to its subtotal gives a warning.

One is a unit test: a few rows typed in by hand, and the rows the model must make of them.
Every purchase in the demo data holds one product. So the test supplies a purchase of two
products with a discount, and checks that each product keeps its own value and gets no part
of the discount.

The extractor has its own tests, which never call Kit:

```
python -m unittest discover -s extract
```

## The AI check

Can an AI agent answer a newsletter owner's questions from these tables, with nobody to ask?
An agent that knows nothing about the project gets the tables, their documentation and a tool
that runs queries, and answers 21 questions such as "How many people unsubscribed in October
2026?". Each answer is compared with a checked one. Where the tables hold an answer, two
different queries must both reach it.

From the tables every run got every question right, on two models, with the documentation and
without it: 20 of 20 in six runs on the first four tables, and 21 of 21 in two runs after the
products table was added. From the demo data in the shape the API gives it, with no models,
one run on a larger model got 17 of 20. Two of the three it missed are things the API does not
hold, a subscriber's state on a past day and the date of a bounce, and those are what the
snapshot is for. The third was a different way to count days. `ai_check/RESULTS.md` has every
run, what went wrong, what was changed, and the limits of the test.

## Layout

```
extract/kit_extract.py       reads Kit's API, loads the raw tables
models/staging/              one model per API object: names and types only
snapshots/                   the daily comparison that keeps the history
models/marts/                the five tables above
tests/                       the checks on the numbers
seeds/                       the demo data, as of the last demo day
scripts/make_demo_data.py    writes the demo data for any of the 60 demo days
scripts/replay_demo.py       plays the 60 demo days through the snapshot
ai_check/                    the 21 questions, the words given to the agent, the kept runs, RESULTS.md
scripts/ai_check.py          prepares a folder for an agent, grades its answers, scores the runs again
```

Built and tested with dbt-core 1.12.7, dbt-duckdb 1.11.1 and DuckDB 2.0.1, on Windows and on Linux.

An independent project: not made by Kit, not affiliated with it and not endorsed by it.
