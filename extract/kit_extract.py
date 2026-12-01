"""Pull a Kit account through Kit's API v4 and load it into DuckDB.

What it does, in order:

1. Reads the API key from .env (KIT_API_KEY). The key is never printed.
2. Asks Kit for subscribers, forms, tags, broadcasts and their stats, and purchases with
   the products in them.
3. Keeps only the columns listed in RAW_TABLES. Names, email addresses, locations and
   custom fields are dropped here: a subscriber is known by Kit's id and nothing else.
4. Stops, and loads nothing, when Kit returns under half the subscribers of the last run:
   a list that short is more likely a broken answer than a real change.
5. Saves the rows under data/raw/<date>/, one file per table, so a day can be looked at later.
6. Replaces the raw tables in kit.duckdb. dbt builds everything else from them.

Run it from the project folder:

    python extract/kit_extract.py

The API shows an account as it is now, not as it was. Run this every day, then
`dbt build --target live`, and the snapshot keeps the history.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE_URL = "https://api.kit.com/v4"
PAGE_SIZE = 1000        # the largest page Kit allows
PAUSE_SECONDS = 0.6     # Kit allows 120 requests per 60 seconds with an API key
MAX_PAGES = 5000        # a stop for a cursor that never ends

# The raw tables: the columns the loader writes and their types. Timestamps stay as the
# text Kit sends ("2026-11-30T09:15:00Z"); the staging models turn them into timestamps.
RAW_TABLES = {
    "subscribers": [
        ("id", "BIGINT"),
        ("state", "VARCHAR"),
        ("created_at", "VARCHAR"),
        ("canceled_at", "VARCHAR"),
        ("source_type", "VARCHAR"),
        ("source_name", "VARCHAR"),
        ("source_mechanism", "VARCHAR"),
        ("source_mechanism_id", "BIGINT"),
        ("referrer_host", "VARCHAR"),
        ("utm_source", "VARCHAR"),
        ("utm_medium", "VARCHAR"),
        ("utm_campaign", "VARCHAR"),
    ],
    "subscriber_tags": [
        ("subscriber_id", "BIGINT"),
        ("tag_id", "BIGINT"),
    ],
    "forms": [
        ("id", "BIGINT"),
        ("name", "VARCHAR"),
        ("type", "VARCHAR"),
        ("format", "VARCHAR"),
        ("archived", "BOOLEAN"),
        ("created_at", "VARCHAR"),
    ],
    "tags": [
        ("id", "BIGINT"),
        ("name", "VARCHAR"),
        ("created_at", "VARCHAR"),
    ],
    "broadcasts": [
        ("id", "BIGINT"),
        ("publication_id", "BIGINT"),
        ("subject", "VARCHAR"),
        ("status", "VARCHAR"),
        ("public", "BOOLEAN"),
        ("created_at", "VARCHAR"),
        ("send_at", "VARCHAR"),
        ("published_at", "VARCHAR"),
    ],
    "broadcast_stats": [
        ("broadcast_id", "BIGINT"),
        ("recipients", "BIGINT"),
        ("emails_opened", "BIGINT"),
        ("total_clicks", "BIGINT"),
        ("unsubscribes", "BIGINT"),
        ("open_rate", "DOUBLE"),
        ("click_rate", "DOUBLE"),
        ("unsubscribe_rate", "DOUBLE"),
        ("show_total_clicks", "BOOLEAN"),
        ("status", "VARCHAR"),
        ("progress", "DOUBLE"),
        ("open_tracking_disabled", "BOOLEAN"),
        ("click_tracking_disabled", "BOOLEAN"),
    ],
    "purchases": [
        ("id", "BIGINT"),
        ("subscriber_id", "BIGINT"),
        ("status", "VARCHAR"),
        ("source", "VARCHAR"),
        ("currency", "VARCHAR"),
        ("transaction_time", "VARCHAR"),
        ("subtotal", "DOUBLE"),
        ("discount", "DOUBLE"),
        ("tax", "DOUBLE"),
        ("total", "DOUBLE"),
    ],
    # One row per product in a purchase. Kit sends the products inside each purchase;
    # "lid" is its id for the line and "pid" the seller's id for the product.
    "purchase_products": [
        ("purchase_id", "BIGINT"),
        ("lid", "VARCHAR"),
        ("pid", "VARCHAR"),
        ("name", "VARCHAR"),
        ("sku", "VARCHAR"),
        ("unit_price", "DOUBLE"),
        ("quantity", "BIGINT"),
    ],
    # One row per question asked of Kit in the latest run: what it answered and how many rows.
    "extract_log": [
        ("endpoint", "VARCHAR"),
        ("http_status", "BIGINT"),
        ("row_count", "BIGINT"),
        ("note", "VARCHAR"),
    ],
}


class KitError(Exception):
    """Kit refused something the extract cannot do without."""


def read_api_key(env_path: Path) -> str:
    """The key from the environment, or from the .env file. Never printed."""
    key = os.environ.get("KIT_API_KEY", "").strip()
    if key:
        return key
    if env_path.exists():
        # utf-8-sig also reads a file that an editor saved with a byte-order mark in front.
        for line in env_path.read_text(encoding="utf-8-sig").splitlines():
            name, _, value = line.partition("=")
            # Only the line that names this key: KIT_API_KEY=... or export KIT_API_KEY=...
            # A line for another name that starts the same way (KIT_API_KEY_OLD=...) is not it.
            if name.strip().removeprefix("export ").strip() == "KIT_API_KEY":
                value = value.strip().strip('"').strip("'")
                if value:
                    return value
    raise KitError(f"KIT_API_KEY was not found in the environment or in {env_path.name}")


class KitClient:
    """Asks Kit one question at a time and waits a little between questions."""

    def __init__(self, api_key: str, pause: float = PAUSE_SECONDS, opener=urllib.request.urlopen):
        self._key = api_key
        self._pause = pause
        self._open = opener

    def get(self, path: str, params: dict | None = None) -> tuple[int, dict]:
        """Returns the HTTP status and the JSON answer (empty when Kit refused)."""
        url = BASE_URL + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        request = urllib.request.Request(url, headers={
            "X-Kit-Api-Key": self._key,
            "Accept": "application/json",
            "User-Agent": "dbt_kit/0.1",
        })
        for attempt in range(3):
            try:
                with self._open(request, timeout=30) as response:
                    status = response.status
                    body = json.loads(response.read().decode("utf-8") or "{}")
            except urllib.error.HTTPError as error:
                status, body = error.code, {}
                if status == 429 and attempt < 2:
                    # Too many questions in a minute: wait as long as Kit says, then ask again.
                    time.sleep(_retry_wait(error))
                    continue
            except (urllib.error.URLError, TimeoutError) as error:
                raise KitError(f"could not reach Kit for {path}: {type(error).__name__}") from None
            time.sleep(self._pause)
            return status, body
        return 429, {}


def _retry_wait(error: urllib.error.HTTPError) -> float:
    try:
        return min(float(error.headers.get("Retry-After", "10")), 60.0)
    except (TypeError, ValueError):
        return 10.0


def fetch_list(client: KitClient, path: str, list_key: str, params: dict | None = None) -> tuple[int, list]:
    """Every page of one list. Returns the last HTTP status and the items read."""
    items: list = []
    after = None
    for _ in range(MAX_PAGES):
        query = dict(params or {})
        query["per_page"] = PAGE_SIZE
        if after:
            query["after"] = after
        status, body = client.get(path, query)
        if status != 200:
            return status, items
        items.extend(body.get(list_key) or [])
        page = body.get("pagination") or {}
        next_cursor = page.get("end_cursor")
        if not page.get("has_next_page") or not next_cursor or next_cursor == after:
            return 200, items
        after = next_cursor
    raise KitError(f"{path} did not end after {MAX_PAGES} pages")


def _text(value):
    """Empty text becomes nothing, so a blank and a missing value look the same."""
    if value is None:
        return None
    value = str(value).strip()
    return value or None


# What a site's name looks like: letters, digits and hyphens, in parts joined by dots.
SITE_SHAPE = re.compile(r"[\w-]+(\.[\w-]+)+")


def _host(url):
    """Only the site a subscriber came from, not the full address of the page.

    Kept only when what is left can be a site's name and nothing else. An address with a
    user name in front of the site, an email address, or plain words give nothing.
    """
    url = _text(url)
    if not url:
        return None
    try:
        parsed = urllib.parse.urlparse(url if "//" in url else "//" + url)
    except ValueError:  # text that cannot be read as an address at all
        return None
    host = parsed.hostname or ""  # the site alone, in lower case: no user name, no port
    if "@" in parsed.netloc or not SITE_SHAPE.fullmatch(host):
        return None
    return host


def _utm(value):
    """A UTM value as it was written in the link, unless it holds an @: that could be an address."""
    value = _text(value)
    if value and "@" in value:
        return None
    return value


def flatten_subscriber(item: dict, canceled_at_by_id: dict) -> dict:
    """One subscriber as one flat row. Name, email address, location and custom fields are left out."""
    attribution = item.get("attribution") or {}
    return {
        "id": item.get("id"),
        "state": _text(item.get("state")),
        "created_at": _text(item.get("created_at")),
        "canceled_at": _text(canceled_at_by_id.get(item.get("id"))),
        "source_type": _text(attribution.get("source_type")),
        "source_name": _text(attribution.get("source_name")),
        "source_mechanism": _text(attribution.get("source_mechanism")),
        "source_mechanism_id": attribution.get("source_mechanism_id"),
        "referrer_host": _host(attribution.get("referrer")),
        "utm_source": _utm(attribution.get("utm_source")),
        "utm_medium": _utm(attribution.get("utm_medium")),
        "utm_campaign": _utm(attribution.get("utm_campaign")),
    }


def subscriber_tag_rows(item: dict) -> list[dict]:
    """One row per tag a subscriber carries."""
    return [
        {"subscriber_id": item.get("id"), "tag_id": tag.get("id")}
        for tag in (item.get("tags") or [])
        if tag.get("id") is not None
    ]


def flatten_form(item: dict) -> dict:
    return {
        "id": item.get("id"),
        "name": _text(item.get("name")),
        "type": _text(item.get("type")),
        "format": _text(item.get("format")),
        "archived": item.get("archived"),
        "created_at": _text(item.get("created_at")),
    }


def flatten_tag(item: dict) -> dict:
    return {
        "id": item.get("id"),
        "name": _text(item.get("name")),
        "created_at": _text(item.get("created_at")),
    }


def flatten_broadcast(item: dict) -> dict:
    return {
        "id": item.get("id"),
        "publication_id": item.get("publication_id"),
        "subject": _text(item.get("subject")),
        "status": _text(item.get("status")),
        "public": item.get("public"),
        "created_at": _text(item.get("created_at")),
        "send_at": _text(item.get("send_at")),
        "published_at": _text(item.get("published_at")),
    }


def flatten_broadcast_stats(item: dict) -> dict:
    """Kit nests the numbers under "stats"; this lifts them next to the broadcast id."""
    stats = item.get("stats") or {}
    return {
        "broadcast_id": item.get("id"),
        "recipients": stats.get("recipients"),
        "emails_opened": stats.get("emails_opened"),
        "total_clicks": stats.get("total_clicks"),
        "unsubscribes": stats.get("unsubscribes"),
        "open_rate": stats.get("open_rate"),
        "click_rate": stats.get("click_rate"),
        "unsubscribe_rate": stats.get("unsubscribe_rate"),
        "show_total_clicks": stats.get("show_total_clicks"),
        "status": _text(stats.get("status")),
        "progress": stats.get("progress"),
        "open_tracking_disabled": stats.get("open_tracking_disabled"),
        "click_tracking_disabled": stats.get("click_tracking_disabled"),
    }


def flatten_purchase(item: dict) -> dict:
    """One purchase as one row. The buyer's email address is left out."""
    return {
        "id": item.get("id"),
        "subscriber_id": item.get("subscriber_id"),
        "status": _text(item.get("status")),
        "source": _text(item.get("source")),
        "currency": _text(item.get("currency")),
        "transaction_time": _text(item.get("transaction_time")),
        "subtotal": item.get("subtotal"),
        "discount": item.get("discount"),
        "tax": item.get("tax"),
        "total": item.get("total"),
    }


def purchase_product_rows(item: dict) -> list[dict]:
    """One row per product in a purchase: which product, how many, and at what price."""
    return [
        {
            "purchase_id": item.get("id"),
            "lid": _text(product.get("lid")),
            "pid": _text(product.get("pid")),
            "name": _text(product.get("name")),
            "sku": _text(product.get("sku")),
            "unit_price": product.get("unit_price"),
            "quantity": product.get("quantity"),
        }
        for product in (item.get("products") or [])
    ]


def _required(client: KitClient, log: list, path: str, list_key: str, params: dict | None = None) -> list:
    """A list the extract cannot do without. Anything but a 200 stops the run."""
    status, items = fetch_list(client, path, list_key, params)
    if status != 200:
        raise KitError(f"Kit answered {status} for {path}; nothing was loaded")
    log.append({"endpoint": path, "http_status": status, "row_count": len(items), "note": None})
    return items


def fetch_broadcast_stats(client: KitClient, log: list, broadcasts: list) -> list:
    """Stats for all broadcasts in one question; if Kit refuses that, one question per broadcast.

    Kit's changelog says the list of stats needs a paid plan and answers 403 on a free one.
    """
    path = "/broadcasts/stats"
    status, items = fetch_list(client, path, "broadcasts")
    if status == 200:
        log.append({"endpoint": path, "http_status": 200, "row_count": len(items), "note": None})
        return [flatten_broadcast_stats(item) for item in items]
    log.append({"endpoint": path, "http_status": status, "row_count": 0,
                "note": "refused; asked for each broadcast instead"})

    rows = []
    last_status = None
    for broadcast in broadcasts:
        if broadcast.get("status") == "draft":
            continue
        last_status, body = client.get(f"/broadcasts/{broadcast['id']}/stats")
        if last_status in (401, 403):
            break  # this account may not read stats at all; asking again changes nothing
        if last_status == 200 and body.get("broadcast"):
            rows.append(flatten_broadcast_stats(body["broadcast"]))
    note = None
    if last_status in (401, 403):
        note = "refused: this account's plan does not give stats through the API"
    log.append({"endpoint": "/broadcasts/{id}/stats", "http_status": last_status,
                "row_count": len(rows), "note": note})
    return rows


def extract(client: KitClient) -> dict:
    """Ask Kit for everything and return the rows for each raw table."""
    log: list = []

    status, account = client.get("/account")
    if status != 200:
        raise KitError(f"Kit answered {status} for /account; check the API key")
    plan = ((account.get("account") or {}).get("plan_type")) or "not given"
    log.append({"endpoint": "/account", "http_status": 200, "row_count": 1, "note": f"plan: {plan}"})

    # Subscribers in every state, with where they signed up and their tags.
    subscribers = _required(client, log, "/subscribers", "subscribers",
                            {"status": "all", "include": "attribution,tags"})
    # Kit gives the cancellation time only when asked for cancelled subscribers alone.
    cancelled = _required(client, log, "/subscribers", "subscribers",
                          {"status": "cancelled", "include": "canceled_at", "slim": "true"})
    log[-1]["note"] = "cancelled only, for canceled_at"
    canceled_at_by_id = {item.get("id"): item.get("canceled_at") for item in cancelled}

    forms = _required(client, log, "/forms", "forms", {"status": "all"})
    tags = _required(client, log, "/tags", "tags")
    # slim=true leaves out the email body and the sender address, which are not needed.
    broadcasts = _required(client, log, "/broadcasts", "broadcasts", {"slim": "true"})
    stats_rows = fetch_broadcast_stats(client, log, broadcasts)

    # Purchases need OAuth; an API key is answered with 401. The table is then left empty.
    status, purchases = fetch_list(client, "/purchases", "purchases")
    log.append({"endpoint": "/purchases", "http_status": status, "row_count": len(purchases),
                "note": None if status == 200 else "refused: purchases need OAuth, an API key cannot read them"})
    if status != 200:
        purchases = []

    return {
        "subscribers": [flatten_subscriber(item, canceled_at_by_id) for item in subscribers],
        "subscriber_tags": [row for item in subscribers for row in subscriber_tag_rows(item)],
        "forms": [flatten_form(item) for item in forms],
        "tags": [flatten_tag(item) for item in tags],
        "broadcasts": [flatten_broadcast(item) for item in broadcasts],
        "broadcast_stats": stats_rows,
        "purchases": [flatten_purchase(item) for item in purchases],
        "purchase_products": [row for item in purchases for row in purchase_product_rows(item)],
        "extract_log": log,
    }


def save_rows(tables: dict, folder: Path) -> None:
    """One JSON file per table. They hold the same rows as the raw tables: no names, no addresses."""
    folder.mkdir(parents=True, exist_ok=True)
    for name, rows in tables.items():
        (folder / f"{name}.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")


def previous_subscriber_count(db_path: Path) -> int | None:
    """How many subscribers the last run loaded. Nothing when there was no run before this one."""
    import duckdb  # installed together with dbt-duckdb

    if not db_path.exists():
        return None
    connection = duckdb.connect(str(db_path), read_only=True)
    try:
        found = connection.execute(
            "select count(*) from information_schema.tables "
            "where table_schema = 'raw' and table_name = 'subscribers'"
        ).fetchone()[0]
        if not found:
            return None
        return connection.execute("select count(*) from raw.subscribers").fetchone()[0]
    finally:
        connection.close()


def shrink_problem(before: int | None, now: int) -> str | None:
    """What is wrong with a subscriber list that is far too short, or nothing when it looks fine.

    The snapshot closes the history of every subscriber who is missing from a load. An empty
    or cut-off answer from Kit would close those histories on the next `dbt build`, and no
    test would notice. Under half of the last run is the line drawn here: a rule of thumb.
    """
    if before and now < before / 2:
        return (f"Kit returned {now} subscribers and the last run loaded {before}. Nothing was "
                "loaded, because the next dbt build would close the history of every subscriber "
                "missing from the list. If the list really is that much shorter, run again with "
                "--accept-fewer.")
    return None


def load(db_path: Path, tables: dict, loaded_at: datetime) -> None:
    """Replace every raw table in one step: either all of them change or none does."""
    import duckdb  # installed together with dbt-duckdb

    connection = duckdb.connect(str(db_path))
    try:
        connection.execute("begin")
        connection.execute("create schema if not exists raw")
        for name, columns in RAW_TABLES.items():
            column_sql = ", ".join(f'"{column}" {kind}' for column, kind in columns)
            connection.execute(f'create or replace table raw."{name}" ({column_sql}, "_loaded_at" TIMESTAMP)')
            rows = tables.get(name) or []
            if rows:
                marks = ", ".join("?" for _ in range(len(columns) + 1))
                connection.executemany(
                    f'insert into raw."{name}" values ({marks})',
                    [[row.get(column) for column, _ in columns] + [loaded_at] for row in rows],
                )
        connection.execute("commit")
    finally:
        connection.close()


def main(argv: list[str] | None = None) -> int:
    project = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Pull a Kit account into DuckDB.")
    parser.add_argument("--db", default=str(project / "kit.duckdb"), help="the DuckDB file to load")
    parser.add_argument("--env", default=str(project / ".env"), help="the file that holds KIT_API_KEY")
    parser.add_argument("--data-dir", default=str(project / "data" / "raw"), help="where the daily files go")
    parser.add_argument("--accept-fewer", action="store_true",
                        help="load even when Kit returns under half the subscribers of the last run")
    args = parser.parse_args(argv)

    try:
        client = KitClient(read_api_key(Path(args.env)))
        tables = extract(client)
    except KitError as error:
        print(f"Stopped: {error}", file=sys.stderr)
        return 1

    problem = shrink_problem(previous_subscriber_count(Path(args.db)), len(tables["subscribers"]))
    if problem and not args.accept_fewer:
        print(f"Stopped: {problem}", file=sys.stderr)
        return 1

    # The run's time in UTC, written without a time zone so every table agrees.
    loaded_at = datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)
    save_rows(tables, Path(args.data_dir) / loaded_at.strftime("%Y-%m-%d"))
    load(Path(args.db), tables, loaded_at)

    # Counts only. Nothing a subscriber could be known by is printed.
    for name in RAW_TABLES:
        if name != "extract_log":
            print(f"{name}: {len(tables[name])} rows")
    for entry in tables["extract_log"]:
        if entry["note"]:
            print(f"note: {entry['endpoint']} ({entry['http_status']}): {entry['note']}")
    print(f"Loaded {args.db} at {loaded_at} UTC")
    return 0


if __name__ == "__main__":
    sys.exit(main())
