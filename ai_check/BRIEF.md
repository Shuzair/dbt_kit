# The brief each agent was given

Every run started a fresh agent with no memory of this project and gave it these words, with
`<folder>` replaced by the folder that `python scripts/ai_check.py prepare <folder>` made.
The agent was never shown `questions.yml`, the README or the SQL of the models. Runs 1 to 6
had 20 questions, and their brief said 20 wherever these words say 21.

## With the documentation

> You are the test subject in a measurement of how well a set of data tables is documented. Answer
> 21 business questions from the tables, using only the documentation that comes with them. Every
> answer is graded automatically against a checked answer key, so nothing rests on your word: a
> wrong answer is caught and is useful information about the documentation.
>
> Work folder (everything you need is in it, and nothing else may be used): `<folder>`
>
> What is in it:
> - questions.md: the 21 questions and the form each answer must take. Read it first.
> - tables.yml: the documentation of every table and column. Read it whole before you start.
> - tables.duckdb: the tables (query them only through the tool below).
> - ask: the tool.
>
> How to use the tool (always from inside the folder):
> - Run a read-only SQL query (DuckDB dialect): `sh ask sql "select count(*) from kit__sales"`
> - Record an answer: `sh ask answer K01 42 "what you counted, and any assumption you made"`
> - If the tables cannot answer a question, record the value CANNOT with a note saying what is missing.
>
> Rules:
> 1. Use only questions.md, tables.yml and queries through the tool. Do not open, list or search
>    any file or folder outside the work folder, and do not use the web.
> 2. Do not change any file. The tool keeps its own log.
> 3. Work on one question at a time: run your queries, record the answer with its note, then start
>    the next. The value is only the number or the name, in the form questions.md asks for;
>    reasoning goes in the note.
> 4. Do not ask me anything. Where a question could be read more than one way, take the reading
>    the documentation supports and say in the note which reading you took.
> 5. Do not guess a value you could not work out from the tables; record CANNOT for it.
>
> When all 21 are recorded, reply with: one line per question (id, the value you recorded), then a
> line naming any file you opened outside the work folder (or "none"), then up to five short lines
> on where the documentation left you unsure.

## Without the documentation (`prepare <folder> bare`)

The same, with four changes:

- The opening says the measurement is of "how far a set of data tables can be understood without
  documentation", and that the questions are answered "from the tables alone".
- There is no tables.yml. The folder list says: "There is no documentation. Look at table and
  column names with queries such as "show tables" and "describe kit__sales"."
- Rule 4 ends: "take the reading you judge the person asking most likely means, and say in the
  note which reading you took."
- The last line asks for "up to five short lines on where you had to guess what a number means".

## The source tables (`prepare <folder> raw`)

The same as without the documentation, with three changes: the opening says "a set of raw data
tables", the folder list says the tables are "the tables as they are loaded from the Kit API",
and the example queries read `demo_subscribers`.

## One more sentence for the smallest model

The runs on the smallest model added: "The model answering is itself what is being measured, so
do the work yourself and do not hand it to another agent."
