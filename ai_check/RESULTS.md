# The AI check: results

**The question.** Can an AI agent answer a newsletter owner's everyday questions from these
tables, with nobody to ask?

**The short answer.** From the tables, yes. Every run got every question right, on two models
(sonnet and the smaller haiku), with the documentation and without it: 20 of 20 in six runs
on four tables, and 21 of 21 in two runs after a fifth table was added. So on this package
the documentation did not change the score. In these runs the agent ran about half as many
queries when it had the documentation.

One run was given the demo data in the shape Kit's API gives it, with no models. It was on
opus, a larger model than the others, and it got 17 of 20. Two of the three it missed are
things the API does not hold: a subscriber's state on a past day and the date of a bounce.

## How the check works

- `questions.yml` holds 21 questions in the words of the person asking, such as "How many
  people unsubscribed in October 2026?". Twenty have a checked answer and two queries that
  reach it by different routes. `python scripts/ai_check.py key` runs both and compares them
  with the checked answer. The twenty-first, "Which link in our emails has been clicked the
  most?", has no answer in the tables. The right answer to it is that the tables cannot say.
- Runs 1 to 6 had 20 questions and four tables. The question without an answer was then
  "Which product has sold the most?", and every agent said the tables could not say. The
  products table was added after run 6, and that question now has a checked answer.
- An agent is started fresh, knowing nothing about this project. It gets a folder with four
  things: the questions, a copy of the tables, their documentation
  (`models/marts/_kit__marts.yml`), and a tool that runs read-only queries and records
  answers. The answer file, the README and the SQL of the models are not in the folder, and
  the agent is told to open nothing outside it. The words it was given are in `BRIEF.md`.
- `python scripts/ai_check.py grade` compares each recorded answer with the checked one.
- Every run is kept in `runs/`: the questions, the documentation as it was on that run, every
  query the agent ran, the answer key it was graded with, and the graded answers with the
  agent's own note on each different one. `python scripts/ai_check.py summary` scores all of
  them again, each with its own key, and `python scripts/ai_check.py why` prints the counts
  used on this page.

The checked answers are those of the demo account with its 60 days of history, so
`python scripts/replay_demo.py` has to be run first.

## The runs

All on 30 November 2026 by the clock of the logs, which is UTC, in Claude Code, at medium
effort. The model names are the ones the tool offers. The exact versions were not recorded.
Model and effort were set when each agent was started; the logs do not hold them.

| Run | What the agent got | Model | Right | Queries |
|---|---|---|---|---|
| `1-sonnet-documented` | the four tables and the first documentation | sonnet | 20 of 20 | 22 |
| `2-sonnet-tables-only` | the four tables | sonnet | 20 of 20 | 38 |
| `3-haiku-documented` | the four tables and the first documentation | haiku | 20 of 20 | 31 |
| `4-haiku-tables-only` | the four tables | haiku | 20 of 20 | 60 |
| `4-haiku-tables-only-b` | the four tables | haiku | 20 of 20 | 64 |
| `5-opus-raw-tables` | the seven source tables, in the shape the API gives them | opus | 17 of 20 | 33 |
| `6-haiku-revised-documentation-a` | the four tables and the documentation as it was after the change below | haiku | 20 of 20 | 21 |
| `7-haiku-documented-five-tables` | the five tables and the documentation as it was on that day | haiku | 21 of 21 | 21 |
| `8-haiku-tables-only-five-tables` | the five tables | haiku | 21 of 21 | 48 |

On the model tables an agent ran 21 to 31 queries with the documentation and 38 to 64 without
it. With it, the agent reads how a number is counted. Without it, the agent tries several
readings against the data before it settles on one.

## From the tables as the API gives them

| Question | Checked answer | Agent | Why |
|---|---|---|---|
| K08 active subscribers at the end of September | 1,302 | 1,299 | The API shows only today's state, so the agent worked backwards from today's rows. See below. |
| K09 subscribers who bounced in October | 5 | cannot say | Kit gives no date for a bounce. "Cannot say" is the right answer from these tables. The date exists only in the history this package keeps. |
| K18 average days from subscribing to the first purchase | 102.09 | 102.2 | A different way to count days. The model counts whole UTC days between the two dates. The agent took the elapsed time, which gives 102.18. |

**K08 in detail.** The agent counted the subscribers created before October who are active
today, or who unsubscribed in October or later: 1,299. The history gives 1,302. The two
differ by 11 subscribers:

- 7 are in the history's count and not in the agent's. Six of them are bounced or complained
  today. Kit does not date either, so the agent assumed they were already gone in September.
  The history saw all six change in October. The seventh unsubscribed on 30 September, after
  that morning's extract.
- 4 are in the agent's count and not in the history's. They signed up on 30 September, after
  that morning's extract.

Neither number is the exact count at midnight. Taking Kit's own times for sign-ups and
unsubscribes, and the history for everything else, it is 1,302 + 4 - 1 = 1,305. The history
is three short because it sees a change only at the next morning's extract. The agent is six
short because today's rows cannot say when a bounce or a complaint happened. The checked
answer is the documented one, 1,302: the state in the last extract taken on that day.

## A fifth table: the products in a purchase

After run 6 the package got `kit__products_sold`, with one row per product in a purchase. Kit
sends the products inside each purchase: a name, the seller's id for the product, a quantity
and a unit price.

"Which product has sold the most?" now has an answer, and the answer depends on what "the
most" means. In the demo the starter pack sold 18 units, the workbook 6 and the course 5. At
the products' prices the course is worth the most: 245.00 against 162.00 for the starter pack.
The documentation says that sold the most means the most units, so the checked answer is the
starter pack.

Two runs on the smaller model, one with the documentation and one without, both got 21 of 21.
Both answered the starter pack. The agent without the documentation saw the other reading too
and wrote:

> By revenue the Demo course leads (245.00 vs 162.00), so the answer depends on counting
> units; units were used.

That note calls the value at the products' prices "revenue". It is not: Kit gives the discount
and the tax for a whole purchase, not for each product, and the table does not split them.
The documentation says so, and the agent without it could not know. In this data the course
was never discounted, so 245.00 happens to be what was paid for it as well.

Both agents answered the new question without an answer, the most clicked link, with "cannot
say".

## What was changed because of the check

With the model tables no answer was wrong, so nothing was changed because of a wrong answer.
One description was rewritten because of what the agents wrote in their notes.

The history table said how to count the subscribers in a state on a past day: "take the rows
where valid_from <= that day and (valid_to is empty or valid_to > that day)". Both agents that
read it answered 1,302, and both noted that the rule could also be read to give 1,300. The
reason is that a date written on its own means the midnight that starts the day, and the
extract is taken at 06:00, so "up to 30 September" stops at the extract of the day before.
The description now gives the rule with the midnights written out and 30 September as a
worked example. In run 6 the agent used it as written.

## What the check shows is missing

- A question about a past day needs a rule. A table with one row per day and state would
  replace the rule with a lookup. It is not built. It would not close the gap of three
  subscribers described above: that takes Kit's own sign-up and unsubscribe times.
- Clicks are held as one number for each email. Kit's API also has a list of the clicks on
  each link in a broadcast. The extractor does not read it, so "Which link in our emails has
  been clicked the most?" cannot be answered.
- Revenue for each product. Where a purchase holds several products, the discount and the tax
  would have to be divided between them by a rule of this package's own. That is not done.

## Limits

- The data is made up, and the questions, the checked answers and the documentation were
  written by the same person. Questions from the people who really ask them are a harder test.
- Few runs. On four tables: two for the smaller model without documentation, one for every
  other case. On five tables: one with the documentation and one without, both on the smaller
  model.
- Every purchase in the demo data holds one product. A purchase of several products is
  covered by a unit test only, and no agent has been asked about one.
- The run on the source tables was made on opus, a larger model than the other runs used, so
  it is not a like-for-like comparison with them.
- Nothing but its instructions stops an agent from opening other files. Each one reported that
  it had opened none.
- Only the value is graded. A right number reached by a wrong route passes.
- In these runs the query tool used the time zone of the computer it ran on, which was not
  UTC. It shows in one place. In the run on the source tables the agent also tried counting
  whole days for K18 and got 102.13; the same query in UTC gives 102.09, the checked answer.
  It answered with the elapsed time, 102.18. What it would have answered with 102.09 in
  front of it is not known. The tool now sets UTC.
- The documentation has changed since the last run. After a review it was made more exact on
  three points: a change that is undone between two extracts is not seen, a removed
  subscriber's last row is dated by the dbt run, and first purchases are numbered whatever
  their status. No run has read the new wording. What each run read is kept in its folder.
- The agent is a general coding agent with a tool that runs SQL. It is not the assistant built
  into a BI tool, and there is no semantic layer between it and the tables.

## Run it again

```
python scripts/replay_demo.py
python scripts/ai_check.py key
python scripts/ai_check.py columns
python scripts/ai_check.py summary
python scripts/ai_check.py why
```

For a new run: `python scripts/ai_check.py prepare <an empty folder>`, give an agent the words
in `BRIEF.md`, then `python scripts/ai_check.py grade <the folder> <a name for the run>`.
