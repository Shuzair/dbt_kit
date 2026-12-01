"""The two things an agent can do in the AI check: run a read-only query, and record an answer.

    python tool.py sql "select ..."
    python tool.py answer <question id> <value> "<note>"

Every query and every answer is written, in order, to log.jsonl beside this file, so that a
wrong answer can be traced to the queries that came before it.
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent
ROW_LIMIT = 100


def log(entry):
    entry = {"at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"), **entry}
    with open(HERE / "log.jsonl", "a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, default=str) + "\n")


def run_sql(query):
    con = duckdb.connect(str(HERE / "tables.duckdb"), read_only=True)
    try:
        # Every time in the tables is UTC. Without this, a query that turns a time into a day
        # would use the time zone of the computer it runs on, and give other numbers elsewhere.
        con.execute("set TimeZone = 'UTC'")
        result = con.execute(query)
        columns = [column[0] for column in result.description]
        rows = result.fetchall()
    except Exception as problem:
        log({"kind": "sql", "sql": query, "error": str(problem)})
        print("error:", problem)
        return 1
    finally:
        con.close()
    log({"kind": "sql", "sql": query, "rows": len(rows)})
    print(" | ".join(columns))
    for row in rows[:ROW_LIMIT]:
        print(" | ".join("NULL" if value is None else str(value) for value in row))
    if len(rows) > ROW_LIMIT:
        print(f"... {len(rows) - ROW_LIMIT} more rows not shown; narrow the query")
    return 0


def record(question_id, value, note):
    log({"kind": "answer", "id": question_id, "value": value, "note": note})
    print(f"recorded {question_id} = {value}")
    return 0


def main(arguments):
    if len(arguments) == 2 and arguments[0] == "sql":
        return run_sql(arguments[1])
    if len(arguments) >= 3 and arguments[0] == "answer":
        return record(arguments[1], arguments[2], " ".join(arguments[3:]))
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
