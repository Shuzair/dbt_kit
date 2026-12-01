"""Play the 60 demo days through the snapshot, one day at a time.

`dbt build` on its own loads the last demo day, so the state history holds one row per
subscriber and nothing has changed yet. This script shows what the history looks like
after 60 daily runs. For each demo day it:

1. writes the demo data as the account looked that morning;
2. runs dbt, so the snapshot compares that day with the day before.

It starts from an empty demo database (kit_demo.duckdb is deleted first) and it only ever
touches the demo target. At the end the files in seeds/ are back at the last day.

    python scripts/replay_demo.py
"""
import os
import sys
import time
from pathlib import Path

from dbt.cli.main import dbtRunner

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT / "scripts"))
import make_demo_data as demo  # noqa: E402


def run_dbt(arguments):
    result = dbtRunner().invoke(arguments)
    if not result.success:
        raise SystemExit("dbt stopped on: dbt " + " ".join(arguments))


def main():
    os.chdir(PROJECT)
    for name in ("kit_demo.duckdb", "kit_demo.duckdb.wal"):
        (PROJECT / name).unlink(missing_ok=True)

    started = time.time()
    try:
        for day in range(1, demo.DAYS + 1):
            demo.write_seeds(day, quiet=True)
            if day < demo.DAYS:
                # Only what the snapshot needs: the subscribers, their staging model, the snapshot.
                # "cautious" leaves out tests that also need tables this short run does not build.
                run_dbt(["--quiet", "build", "--target", "demo", "--select", "+snap_kit__subscribers",
                         "--indirect-selection", "cautious"])
                if day % 10 == 0:
                    print(f"day {day} of {demo.DAYS} done")
            else:
                # The last day builds everything and runs every test.
                run_dbt(["build", "--target", "demo"])
    finally:
        demo.write_seeds(demo.DAYS, quiet=True)  # leave seeds/ as it is kept in git
    print(f"Played {demo.DAYS} days in {time.time() - started:.0f} seconds. The result is in kit_demo.duckdb.")


if __name__ == "__main__":
    main()
