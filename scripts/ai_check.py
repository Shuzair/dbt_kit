"""The AI check: can an AI agent answer everyday questions from the documented tables alone?

    python scripts/ai_check.py key                       check the answer key against the database
    python scripts/ai_check.py columns                   list the columns the documentation does not describe
    python scripts/ai_check.py prepare <folder>          make a folder for an agent to work in
    python scripts/ai_check.py prepare <folder> bare     the same, without the documentation
    python scripts/ai_check.py prepare <folder> raw      the source tables instead, without documentation
    python scripts/ai_check.py grade <folder> [<name>]   score the agent's answers; with a name,
                                                         keep the run in ai_check/runs/<name>
    python scripts/ai_check.py summary                   score every kept run again, one line each
    python scripts/ai_check.py why                       run ai_check/why.sql: the counts behind the
                                                         answers that came out different

ai_check/questions.yml holds each question, its checked answer, and two queries that reach that
answer by different routes. The agent never sees that file. `prepare` gives it four things: the
questions, the documentation of the tables, a copy of the tables, and a tool that runs read-only
queries and records answers. A bare folder leaves the documentation out, to show what the
documentation adds. A raw folder holds the tables as they arrive from the source, to show what
the models add.

A kept run holds the answer key it was graded with (key.yml), and `summary` scores it with that
key. So when the tables or the questions change later, an old run keeps the score it earned.
"""
import json
import shutil
import sys
from decimal import Decimal
from pathlib import Path

import duckdb
import yaml

ROOT = Path(__file__).resolve().parent.parent
CHECK = ROOT / "ai_check"


def load():
    return yaml.safe_load((CHECK / "questions.yml").read_text(encoding="utf-8"))


def as_number(text):
    """The number in '34.6%', '$1,502,020' or '34.6'. None when the text is not a number."""
    cleaned = str(text).strip().replace(",", "").replace("$", "").replace("%", "")
    try:
        return float(cleaned)
    except ValueError:
        return None


def plain(text):
    """Letters and digits only, lower case, so that 'Product usage' matches 'product_usage'."""
    return "".join(character for character in str(text).lower() if character.isalnum())


def verdict(question, value):
    """right, different or no answer."""
    expect = question["expect"]
    if value is None:
        return "no answer"
    if expect == "CANNOT" or plain(value) == "cannot":
        return "right" if plain(value) == plain(expect) else "different"
    if isinstance(expect, (int, float)):
        number = as_number(value)
        if number is None:
            return "different"
        return "right" if abs(number - expect) <= question.get("within", 0) + 1e-9 else "different"
    accepted = [expect] + question.get("also", [])
    return "right" if plain(value) in {plain(option) for option in accepted} else "different"


def answer_key(questions):
    """What grading needs of each question: its id, the checked answer, and what else counts as right."""
    return [{field: question[field] for field in ("id", "expect", "within", "also") if field in question}
            for question in questions]


def one_value(con, query):
    rows = con.execute(query).fetchall()
    if len(rows) != 1 or len(rows[0]) != 1:
        return f"(returned {len(rows)} rows, one value was expected)"
    value = rows[0][0]
    return float(value) if isinstance(value, Decimal) else value


def key():
    """Run both queries of every question against the project's own database."""
    spec = load()
    con = duckdb.connect(str(ROOT / spec["database"]), read_only=True)
    problems = 0
    for question in spec["questions"]:
        found = []
        for route in ("sql", "second"):
            if route in question:
                value = one_value(con, question[route])
                same = verdict(question, value) == "right"
                problems += not same
                found.append(f"{route} gives {value}" + ("" if same else "  DIFFERENT"))
        print(f"{question['id']}  checked answer {question['expect']}   "
              + ("   ".join(found) or "no table holds this"))
    print(f"{len(spec['questions'])} questions, {problems} queries that differ from the checked answer")
    return 1 if problems else 0


def columns():
    """Columns that are in a table the agent gets but have no description in the documentation."""
    spec = load()
    documentation = yaml.safe_load((ROOT / spec["documentation"]).read_text(encoding="utf-8"))
    described = {model["name"]: {column["name"] for column in model.get("columns", []) if column.get("description")}
                 for model in documentation["models"]}
    con = duckdb.connect(str(ROOT / spec["database"]), read_only=True)
    missing = 0
    for table in spec["tables"]:
        in_table = [row[0] for row in con.execute(
            "select column_name from information_schema.columns "
            "where table_schema = 'main' and table_name = ? order by ordinal_position", [table]).fetchall()]
        without = [name for name in in_table if name not in described.get(table, set())]
        missing += len(without)
        print(f"{table}: " + (", ".join(without) if without else "every column is described"))
    print(f"{missing} columns without a description")
    return 1 if missing else 0


def prepare(folder, kind="documented"):
    """Everything the agent gets, and nothing else. kind is documented, bare or raw."""
    spec = load()
    folder = Path(folder).resolve()
    if folder.exists() and any(folder.iterdir()):
        sys.exit(f"{folder} is not empty")
    folder.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect(str(folder / "tables.duckdb"))
    con.execute(f"attach '{(ROOT / spec['database']).as_posix()}' as project (read_only)")
    for table in spec["raw_tables"] if kind == "raw" else spec["tables"]:
        con.execute(f'create table "{table}" as select * from project.main."{table}"')
    con.execute("detach project")
    con.close()

    shutil.copyfile(CHECK / "agent_tool.py", folder / "tool.py")
    if kind == "documented":
        shutil.copyfile(ROOT / spec["documentation"], folder / "tables.yml")
        opening = [spec["intro"].strip() + " Answer each question from the tables, counting the way the "
                   "documentation of the tables says each number is counted.", "",
                   "`tables.yml` describes every table and column. The tables are in `tables.duckdb`."]
    elif kind == "bare":
        opening = [spec["intro"].strip() + " Answer each question from the tables.", "",
                   "The tables are in `tables.duckdb`. They come without documentation: work from the names "
                   "of the tables and columns and from the data itself."]
    else:
        opening = [spec["intro"].strip() + " Answer each question from the tables.", "",
                   "The tables are in `tables.duckdb`. They are the tables as they arrive from the source, "
                   "and they come without documentation: work from the names of the tables and columns and "
                   "from the data itself."]

    first = spec["questions"][0]["id"]
    lines = ["# Questions", ""] + opening + ["",
             "- Run a query: `sh ask sql \"select count(*) from some_table\"`",
             f"- Record an answer: `sh ask answer {first} 42 \"what you counted, and any assumption you made\"`",
             f"- When the tables cannot answer a question: `sh ask answer {first} CANNOT \"what is missing\"`", "",
             "The value is only the number or the name. Everything else goes in the note.",
             "Work on one question at a time and record its answer before starting the next.",
             "Recording an answer again replaces the earlier one.", "",
             "| Id | Question | Give the answer as |", "|---|---|---|"]
    lines += [f"| {question['id']} | {question['ask']} | {question['form']} |" for question in spec["questions"]]
    (folder / "questions.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    launcher = f'#!/bin/sh\n"{Path(sys.executable).as_posix()}" "{(folder / "tool.py").as_posix()}" "$@"\n'
    (folder / "ask").write_text(launcher, encoding="utf-8", newline="\n")
    print(f"ready: {folder}")
    return 0


def read_log(folder):
    """The agent's answers, the last one per question, each with the queries that came before it."""
    answers, since_last_answer, queries = {}, [], []
    for line in (folder / "log.jsonl").read_text(encoding="utf-8").splitlines():
        entry = json.loads(line)
        if entry["kind"] == "sql":
            since_last_answer.append(entry)
            queries.append(entry)
        else:
            answers[entry["id"]] = {**entry, "queries": since_last_answer}
            since_last_answer = []
    return answers, queries


def grade(folder, name=None):
    spec = load()
    folder = Path(folder).resolve()
    answers, queries = read_log(folder)

    table = ["| Id | Question | Checked answer | Agent's answer | Verdict |", "|---|---|---|---|---|"]
    detail = []
    right = 0
    for question in spec["questions"]:
        answer = answers.get(question["id"], {})
        outcome = verdict(question, answer.get("value"))
        right += outcome == "right"
        table.append(f"| {question['id']} | {question['ask']} | {question['expect']} "
                     f"| {answer.get('value', '')} | {outcome} |")
        if outcome != "right":
            detail += ["", f"### {question['id']}  {question['ask']}", "",
                       f"Checked answer: {question['expect']}. Agent's answer: {answer.get('value', 'none')}.", "",
                       f"Agent's note: {answer.get('note', '')}", "", "Queries it ran just before:", ""]
            detail += [f"    {query['sql']}" + (f"\n    -- error: {query['error']}" if "error" in query else "")
                       for query in answer.get("queries", [])]
    unknown = sorted(set(answers) - {question["id"] for question in spec["questions"]})
    summary = (f"{right} of {len(spec['questions'])} right. {len(queries)} queries, "
               f"{sum(1 for query in queries if 'error' in query)} of them with an error."
               + (f" Answers for ids that are not questions: {', '.join(unknown)}." if unknown else ""))
    report = [f"# {name or folder.name}", "", summary, ""] + table
    if detail:
        report += ["", "## Where the answer was different"] + detail
    (folder / "graded.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    print("\n".join(table))
    print(summary)

    if name:
        kept = CHECK / "runs" / name
        kept.mkdir(parents=True, exist_ok=True)
        for file_name in ("questions.md", "tables.yml", "log.jsonl", "graded.md"):
            if (folder / file_name).exists():          # only a documented folder has tables.yml
                shutil.copyfile(folder / file_name, kept / file_name)
        (kept / "key.yml").write_text(yaml.safe_dump(answer_key(spec["questions"]), sort_keys=False),
                                      encoding="utf-8")
        print(f"kept in {kept}")
    return 0


def run_number(path):
    """The number a kept run's name starts with, so that run 10 is listed after run 9."""
    first = path.name.split("-")[0]
    return (int(first) if first.isdigit() else 0, path.name)


def summary():
    """Score every kept run again from its log, so the table in RESULTS.md can be checked.

    Each run is scored with the answer key kept beside it: the checked answers as they were when it ran.
    """
    spec = load()
    kept_runs = [path for path in (CHECK / "runs").iterdir() if (path / "log.jsonl").exists()]
    for kept in sorted(kept_runs, key=run_number):
        answers, queries = read_log(kept)
        key_file = kept / "key.yml"
        questions = yaml.safe_load(key_file.read_text(encoding="utf-8")) if key_file.exists() else spec["questions"]
        different = [question["id"] for question in questions
                     if verdict(question, answers.get(question["id"], {}).get("value")) != "right"]
        print(f"{kept.name:<36} {len(questions) - len(different):>2} of {len(questions)}   "
              f"{len(queries):>3} queries" + (f"   different: {' '.join(different)}" if different else ""))
    return 0


def why():
    """Run each query in ai_check/why.sql and print its rows under the comment that says what it shows.

    The file is cut at every semicolon, so a comment in it must not contain one.
    """
    spec = load()
    con = duckdb.connect(str(ROOT / spec["database"]), read_only=True)
    for block in (CHECK / "why.sql").read_text(encoding="utf-8").split(";"):
        lines = block.strip().splitlines()
        query = "\n".join(line for line in lines if not line.startswith("--"))
        if not query.strip():
            continue
        print("\n".join(line for line in lines if line.startswith("--")))
        for row in con.execute(query).fetchall():
            print("    " + "  |  ".join(str(value) for value in row))
    return 0


if __name__ == "__main__":
    arguments = sys.argv[1:]
    if arguments == ["key"]:
        sys.exit(key())
    if arguments == ["summary"]:
        sys.exit(summary())
    if arguments == ["why"]:
        sys.exit(why())
    if arguments == ["columns"]:
        sys.exit(columns())
    if len(arguments) == 2 and arguments[0] == "prepare":
        sys.exit(prepare(arguments[1]))
    if len(arguments) == 3 and arguments[0] == "prepare" and arguments[2] in ("bare", "raw"):
        sys.exit(prepare(arguments[1], kind=arguments[2]))
    if len(arguments) in (2, 3) and arguments[0] == "grade":
        sys.exit(grade(*arguments[1:]))
    print(__doc__)
    sys.exit(2)
