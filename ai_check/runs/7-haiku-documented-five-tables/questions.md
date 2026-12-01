# Questions

These are questions the owner of a newsletter asks about their own Kit account: subscribers, emails and sales. The account is a demo account. Answer each question from the tables, counting the way the documentation of the tables says each number is counted.

`tables.yml` describes every table and column. The tables are in `tables.duckdb`.

- Run a query: `sh ask sql "select count(*) from some_table"`
- Record an answer: `sh ask answer K01 42 "what you counted, and any assumption you made"`
- When the tables cannot answer a question: `sh ask answer K01 CANNOT "what is missing"`

The value is only the number or the name. Everything else goes in the note.
Work on one question at a time and record its answer before starting the next.
Recording an answer again replaces the earlier one.

| Id | Question | Give the answer as |
|---|---|---|
| K01 | How many subscribers has the account ever had? | a whole number |
| K02 | How many active subscribers do we have today? | a whole number |
| K03 | How many new subscribers signed up in October 2026? | a whole number |
| K04 | Which form or page has brought in the most subscribers? | the name of the form or page |
| K05 | How many people unsubscribed in October 2026? | a whole number |
| K06 | What was our net subscriber growth in the week from Monday 12 October to Sunday 18 October 2026? | a whole number |
| K07 | What share of the people who signed up through the Demo newsletter page have unsubscribed? | a percentage with one decimal, like 41.5 |
| K08 | How many active subscribers did we have at the end of September 2026? | a whole number |
| K09 | How many subscribers bounced in October 2026? | a whole number |
| K10 | What is the largest number of sign-ups we have had in a single day? | a whole number |
| K11 | Which email had the highest open rate? | the subject of the email |
| K12 | What is the open rate across all the emails we have sent? | a percentage with two decimals, like 41.52 |
| K13 | What was the click rate of the email "Demo issue 7"? | a percentage with two decimals, like 4.15 |
| K14 | What is our total revenue from sales? | an amount, without a currency sign |
| K15 | How many different people have bought something? | a whole number |
| K16 | How many of our purchases were made by someone who had bought before? | a whole number |
| K17 | Buyers who signed up through which form or page have brought in the most revenue? | the name of the form or page |
| K18 | On average, how many days pass between someone subscribing and their first purchase? | days with one decimal, like 12.3 |
| K19 | What share of the people who subscribed since 1 September 2026 have bought something? | a percentage with one decimal, like 4.1 |
| K20 | Which product has sold the most? | the name of the product |
| K21 | Which link in our emails has been clicked the most? | the address of the link |
