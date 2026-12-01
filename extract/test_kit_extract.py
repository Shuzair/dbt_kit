"""Tests for the extractor. No test talks to Kit: every answer here is made up.

Run from the project folder:  python -m unittest discover -s extract
"""
import contextlib
import io
import json
import tempfile
import unittest
import urllib.error
from datetime import datetime
from pathlib import Path
from unittest import mock

import kit_extract as kx

try:
    import duckdb
except ImportError:  # the loader test needs it; the rest do not
    duckdb = None


def subscriber(sub_id, state="active", **extra):
    """A subscriber shaped like Kit's documentation example, with made-up values."""
    item = {
        "id": sub_id,
        "state": state,
        "first_name": "Made Up",
        "email_address": f"person{sub_id}@example.com",
        "created_at": "2026-10-01T08:00:00Z",
        "fields": {"category": "One"},
        "location": {"city": "Nowhere", "country": "ZZ"},
        "attribution": {
            "referrer": "https://t.co/abc123?who=someone",
            "utm_source": "twitter",
            "utm_medium": "",
            "utm_campaign": None,
            "source_type": "form_subscription",
            "source_name": "Welcome Form",
            "source_mechanism": "landing_page",
            "source_mechanism_id": None,
        },
        "tags": [{"id": 1, "name": "VIP"}],
    }
    item.update(extra)
    return item


def purchase(purchase_id):
    """A purchase shaped like Kit's documentation example, with made-up values: two products in one purchase."""
    return {
        "id": purchase_id,
        "transaction_id": "T-1",
        "status": "paid",
        "source": "Made Up Shop",
        "email_address": "buyer@example.com",
        "subscriber_id": 10,
        "currency": "USD",
        "transaction_time": "2026-10-10T12:00:00Z",
        "subtotal": 37.0,
        "discount": 0.0,
        "tax": 0.0,
        "total": 37.0,
        "products": [
            {"quantity": 2, "lid": "L-1", "unit_price": 9.0, "sku": None, "name": "Small thing", "pid": "P-1"},
            {"quantity": 1, "lid": "L-2", "unit_price": 19.0, "sku": " ", "name": "Bigger thing", "pid": "P-2"},
        ],
    }


class FakeClient:
    """Answers from a table of made-up replies and remembers what was asked."""

    def __init__(self, replies):
        self.replies = replies
        self.asked = []

    def get(self, path, params=None):
        params = params or {}
        self.asked.append((path, dict(params)))
        key = path
        if path == "/subscribers":
            key = f"/subscribers status={params.get('status')}"
        reply = self.replies.get(key, (404, {}))
        return reply(params) if callable(reply) else reply


def page(list_key, items, end_cursor=None):
    return 200, {list_key: items, "pagination": {"has_next_page": bool(end_cursor), "end_cursor": end_cursor}}


def standard_replies():
    return {
        "/account": (200, {"account": {"id": 1, "plan_type": "free"}}),
        "/subscribers status=all": page("subscribers", [subscriber(10), subscriber(11, state="cancelled")]),
        "/subscribers status=cancelled": page("subscribers", [{"id": 11, "canceled_at": "2026-10-20T09:00:00Z"}]),
        "/forms": page("forms", [{"id": 5, "name": "Welcome Form", "type": "hosted", "format": None,
                                  "archived": False, "created_at": "2026-09-01T00:00:00Z"}]),
        "/tags": page("tags", [{"id": 1, "name": "VIP", "created_at": "2026-09-01T00:00:00Z"}]),
        "/broadcasts": page("broadcasts", [
            {"id": 30, "subject": "Sent one", "status": "completed", "public": False,
             "created_at": "2026-10-05T00:00:00Z", "send_at": "2026-10-06T09:00:00Z", "published_at": None},
            {"id": 31, "subject": "Not sent", "status": "draft", "public": False,
             "created_at": "2026-10-07T00:00:00Z", "send_at": None, "published_at": None},
        ]),
        "/broadcasts/stats": page("broadcasts", [
            {"id": 30, "stats": {"recipients": 2, "emails_opened": 1, "open_rate": 50.0, "status": "completed"}},
        ]),
        "/purchases": (401, {}),
    }


class FlattenTests(unittest.TestCase):
    def test_subscriber_row_holds_nothing_personal(self):
        row = kx.flatten_subscriber(subscriber(10), {})
        text = json.dumps(row)
        for personal in ("Made Up", "example.com", "Nowhere", "category", "someone"):
            self.assertNotIn(personal, text)

    def test_referrer_is_cut_down_to_the_site(self):
        row = kx.flatten_subscriber(subscriber(10), {})
        self.assertEqual(row["referrer_host"], "t.co")

    def test_referrer_keeps_a_site_and_nothing_else(self):
        kept = {
            "https://t.co/abc123?who=someone": "t.co",
            "T.CO/abc": "t.co",                                    # no https:// in front
            "https://Example.com:8443/page": "example.com",        # the port is not part of the site
            "https://medium.com/@writer/a-post": "medium.com",     # an @ after the site is part of the page
            "example.com?email=jane@example.org": "example.com",
        }
        for referrer, site in kept.items():
            self.assertEqual(kx._host(referrer), site, referrer)

        dropped = [
            "https://jane.doe@example.com:pw@site.com/x",          # a user name in front of the site
            "mailto:jane@example.com",
            "jane@example.com",
            "a friend's newsletter",
            "localhost:3000",
            "http://[not an address",
            "",
            None,
        ]
        for referrer in dropped:
            self.assertIsNone(kx._host(referrer), referrer)

    def test_a_utm_value_that_could_be_an_address_is_dropped(self):
        item = subscriber(10)
        item["attribution"].update(utm_source="jane@example.org", utm_campaign="spring-launch")
        row = kx.flatten_subscriber(item, {})
        self.assertIsNone(row["utm_source"])
        self.assertEqual(row["utm_campaign"], "spring-launch")

    def test_empty_text_becomes_nothing(self):
        row = kx.flatten_subscriber(subscriber(10), {})
        self.assertIsNone(row["utm_medium"])
        self.assertIsNone(row["utm_campaign"])

    def test_subscriber_without_attribution(self):
        row = kx.flatten_subscriber({"id": 3, "state": "active", "created_at": "2026-10-01T08:00:00Z"}, {})
        self.assertIsNone(row["source_type"])
        self.assertIsNone(row["referrer_host"])

    def test_cancellation_time_is_joined_by_id(self):
        row = kx.flatten_subscriber(subscriber(11, state="cancelled"), {11: "2026-10-20T09:00:00Z"})
        self.assertEqual(row["canceled_at"], "2026-10-20T09:00:00Z")

    def test_every_row_has_exactly_the_columns_of_its_table(self):
        rows = {
            "subscribers": kx.flatten_subscriber(subscriber(10), {}),
            "subscriber_tags": kx.subscriber_tag_rows(subscriber(10))[0],
            "forms": kx.flatten_form({"id": 1}),
            "tags": kx.flatten_tag({"id": 1}),
            "broadcasts": kx.flatten_broadcast({"id": 1}),
            "broadcast_stats": kx.flatten_broadcast_stats({"id": 1, "stats": {}}),
            "purchases": kx.flatten_purchase({"id": 1, "email_address": "buyer@example.com"}),
            "purchase_products": kx.purchase_product_rows(purchase(1))[0],
        }
        for table, row in rows.items():
            self.assertEqual(list(row), [column for column, _ in kx.RAW_TABLES[table]], table)

    def test_purchase_row_leaves_out_the_buyer_address(self):
        row = kx.flatten_purchase({"id": 1, "email_address": "buyer@example.com", "total": 5.0})
        self.assertNotIn("buyer@example.com", json.dumps(row))

    def test_a_purchase_gives_one_row_per_product(self):
        rows = kx.purchase_product_rows(purchase(7))
        self.assertEqual([(row["purchase_id"], row["lid"], row["pid"], row["quantity"], row["unit_price"])
                          for row in rows], [(7, "L-1", "P-1", 2, 9.0), (7, "L-2", "P-2", 1, 19.0)])
        self.assertEqual([row["sku"] for row in rows], [None, None])   # a blank sku and a missing one look the same
        self.assertNotIn("buyer@example.com", json.dumps(rows))

    def test_a_purchase_without_products_gives_no_rows(self):
        self.assertEqual(kx.purchase_product_rows({"id": 1}), [])
        self.assertEqual(kx.purchase_product_rows({"id": 1, "products": None}), [])


class FetchListTests(unittest.TestCase):
    def test_follows_the_cursor_to_the_last_page(self):
        def tags(params):
            if params.get("after") == "c1":
                return page("tags", [{"id": 2}])
            return page("tags", [{"id": 1}], end_cursor="c1")

        client = FakeClient({"/tags": tags})
        status, items = kx.fetch_list(client, "/tags", "tags")
        self.assertEqual((status, [item["id"] for item in items]), (200, [1, 2]))
        self.assertEqual(len(client.asked), 2)

    def test_a_cursor_that_repeats_does_not_loop(self):
        client = FakeClient({"/tags": lambda params: page("tags", [{"id": 1}], end_cursor="same")})
        status, items = kx.fetch_list(client, "/tags", "tags")
        self.assertEqual(status, 200)
        self.assertEqual(len(client.asked), 2)

    def test_a_refusal_is_returned_not_raised(self):
        status, items = kx.fetch_list(FakeClient({"/purchases": (401, {})}), "/purchases", "purchases")
        self.assertEqual((status, items), (401, []))


class ExtractTests(unittest.TestCase):
    def test_tables_and_counts(self):
        tables = kx.extract(FakeClient(standard_replies()))
        self.assertEqual(len(tables["subscribers"]), 2)
        self.assertEqual(tables["subscriber_tags"], [{"subscriber_id": 10, "tag_id": 1},
                                                    {"subscriber_id": 11, "tag_id": 1}])
        cancelled = [row for row in tables["subscribers"] if row["id"] == 11][0]
        self.assertEqual(cancelled["canceled_at"], "2026-10-20T09:00:00Z")
        self.assertEqual(tables["broadcast_stats"][0]["open_rate"], 50.0)

    def test_purchases_refused_leaves_an_empty_table_and_a_note(self):
        tables = kx.extract(FakeClient(standard_replies()))
        self.assertEqual(tables["purchases"], [])
        self.assertEqual(tables["purchase_products"], [])
        entry = [row for row in tables["extract_log"] if row["endpoint"] == "/purchases"][0]
        self.assertEqual(entry["http_status"], 401)
        self.assertIn("OAuth", entry["note"])

    def test_purchases_answered_fill_both_tables(self):
        replies = standard_replies()
        replies["/purchases"] = page("purchases", [purchase(7), purchase(8)])
        tables = kx.extract(FakeClient(replies))
        self.assertEqual([row["id"] for row in tables["purchases"]], [7, 8])
        self.assertEqual([(row["purchase_id"], row["lid"]) for row in tables["purchase_products"]],
                         [(7, "L-1"), (7, "L-2"), (8, "L-1"), (8, "L-2")])
        entry = [row for row in tables["extract_log"] if row["endpoint"] == "/purchases"][0]
        self.assertEqual((entry["http_status"], entry["row_count"], entry["note"]), (200, 2, None))

    def test_stats_list_refused_falls_back_to_one_question_per_sent_broadcast(self):
        replies = standard_replies()
        replies["/broadcasts/stats"] = (403, {})
        replies["/broadcasts/30/stats"] = (200, {"broadcast": {"id": 30, "stats": {"recipients": 2}}})
        client = FakeClient(replies)
        tables = kx.extract(client)
        self.assertEqual([row["broadcast_id"] for row in tables["broadcast_stats"]], [30])
        asked = [path for path, _ in client.asked]
        self.assertIn("/broadcasts/30/stats", asked)
        self.assertNotIn("/broadcasts/31/stats", asked)  # a draft has no stats to ask for

    def test_stats_refused_everywhere_leaves_an_empty_table_and_a_note(self):
        replies = standard_replies()
        replies["/broadcasts/stats"] = (403, {})
        replies["/broadcasts/30/stats"] = (403, {})
        tables = kx.extract(FakeClient(replies))
        self.assertEqual(tables["broadcast_stats"], [])
        self.assertIn("plan", tables["extract_log"][-2]["note"])

    def test_a_needed_list_refused_stops_the_run(self):
        replies = standard_replies()
        replies["/forms"] = (500, {})
        with self.assertRaises(kx.KitError):
            kx.extract(FakeClient(replies))

    def test_a_bad_key_stops_the_run(self):
        with self.assertRaises(kx.KitError):
            kx.extract(FakeClient({"/account": (401, {})}))


class ClientTests(unittest.TestCase):
    def test_key_goes_in_the_header_and_never_in_the_address(self):
        seen = {}

        class Answer(io.BytesIO):
            status = 200

        def opener(request, timeout):
            seen["url"] = request.full_url
            seen["header"] = request.get_header("X-kit-api-key")
            return Answer(b'{"ok": true}')

        client = kx.KitClient("secret-key", pause=0, opener=opener)
        status, body = client.get("/tags", {"per_page": 5})
        self.assertEqual((status, body), (200, {"ok": True}))
        self.assertEqual(seen["header"], "secret-key")
        self.assertNotIn("secret-key", seen["url"])

    def test_a_refusal_comes_back_as_a_status(self):
        def opener(request, timeout):
            raise urllib.error.HTTPError(request.full_url, 403, "Forbidden", {}, None)

        self.assertEqual(kx.KitClient("k", pause=0, opener=opener).get("/x"), (403, {}))

    def test_too_many_requests_is_tried_again_at_most_three_times(self):
        calls = []

        def opener(request, timeout):
            calls.append(1)
            raise urllib.error.HTTPError(request.full_url, 429, "Too Many", {"Retry-After": "0"}, None)

        with mock.patch.object(kx.time, "sleep"):
            status, _ = kx.KitClient("k", pause=0, opener=opener).get("/x")
        self.assertEqual((status, len(calls)), (429, 3))

    def test_no_connection_stops_with_a_plain_message(self):
        def opener(request, timeout):
            raise urllib.error.URLError("no network")

        with self.assertRaises(kx.KitError):
            kx.KitClient("k", pause=0, opener=opener).get("/x")


class KeyTests(unittest.TestCase):
    def test_key_is_read_from_the_env_file(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(kx.os.environ, {}, clear=True):
            env = Path(folder) / ".env"
            env.write_text('OTHER=1\nKIT_API_KEY="abc123"\n', encoding="utf-8")
            self.assertEqual(kx.read_api_key(env), "abc123")

    def test_missing_key_is_an_error(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(kx.os.environ, {}, clear=True):
            with self.assertRaises(kx.KitError):
                kx.read_api_key(Path(folder) / ".env")

    def test_only_the_line_with_exactly_this_name_is_the_key(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(kx.os.environ, {}, clear=True):
            env = Path(folder) / ".env"
            env.write_text("KIT_API_KEY_OLD=old-one\n# KIT_API_KEY=in-a-comment\nKIT_API_KEY = new-one\n",
                           encoding="utf-8")
            self.assertEqual(kx.read_api_key(env), "new-one")
            env.write_text("KIT_API_KEY_OLD=old-one\n", encoding="utf-8")
            with self.assertRaises(kx.KitError):
                kx.read_api_key(env)

    def test_export_in_front_and_a_byte_order_mark_are_read(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(kx.os.environ, {}, clear=True):
            env = Path(folder) / ".env"
            env.write_text("export KIT_API_KEY='abc123'\n", encoding="utf-8")
            self.assertEqual(kx.read_api_key(env), "abc123")
            env.write_text("KIT_API_KEY=abc123\n", encoding="utf-8-sig")   # as some editors save it
            self.assertEqual(kx.read_api_key(env), "abc123")


@unittest.skipIf(duckdb is None, "duckdb is not installed")
class LoadTests(unittest.TestCase):
    def test_tables_are_replaced_and_empty_ones_still_exist(self):
        tables = kx.extract(FakeClient(standard_replies()))
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "test.duckdb"
            kx.load(db, tables, datetime(2026, 11, 30, 6, 0, 0))
            kx.load(db, tables, datetime(2026, 12, 1, 6, 0, 0))  # a second day replaces the first
            connection = duckdb.connect(str(db))
            try:
                count = connection.execute("select count(*) from raw.subscribers").fetchone()[0]
                purchases = connection.execute("select count(*) from raw.purchases").fetchone()[0]
                loaded = connection.execute("select distinct _loaded_at from raw.subscribers").fetchall()
                columns = [row[0] for row in connection.execute("describe raw.subscribers").fetchall()]
            finally:
                connection.close()
        self.assertEqual((count, purchases), (2, 0))
        self.assertEqual(loaded, [(datetime(2026, 12, 1, 6, 0, 0),)])
        for personal in ("first_name", "email_address"):
            self.assertNotIn(personal, columns)

    def test_products_are_loaded_beside_their_purchases(self):
        replies = standard_replies()
        replies["/purchases"] = page("purchases", [purchase(7)])
        tables = kx.extract(FakeClient(replies))
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "test.duckdb"
            kx.load(db, tables, datetime(2026, 12, 1, 6, 0, 0))
            connection = duckdb.connect(str(db))
            try:
                purchases = connection.execute("select count(*) from raw.purchases").fetchone()[0]
                products = connection.execute(
                    "select purchase_id, lid, quantity, unit_price from raw.purchase_products order by lid").fetchall()
                columns = [row[0] for row in connection.execute("describe raw.purchases").fetchall()]
            finally:
                connection.close()
        self.assertEqual(purchases, 1)
        self.assertEqual(products, [(7, "L-1", 2, 9.0), (7, "L-2", 1, 19.0)])
        self.assertNotIn("email_address", columns)

    def test_saved_files_hold_the_same_rows(self):
        tables = kx.extract(FakeClient(standard_replies()))
        with tempfile.TemporaryDirectory() as folder:
            kx.save_rows(tables, Path(folder) / "2026-11-30")
            saved = json.loads((Path(folder) / "2026-11-30" / "subscribers.json").read_text(encoding="utf-8"))
        self.assertEqual(saved, tables["subscribers"])
        self.assertNotIn("example.com", json.dumps(saved))


class ShortListTests(unittest.TestCase):
    """A subscriber list far shorter than the last one is not loaded: the snapshot would close histories."""

    def test_under_half_of_the_last_run_is_a_problem(self):
        self.assertIn("--accept-fewer", kx.shrink_problem(1866, 0))
        self.assertIsNotNone(kx.shrink_problem(1866, 932))

    def test_a_first_run_an_empty_account_and_an_ordinary_change_are_fine(self):
        self.assertIsNone(kx.shrink_problem(None, 0))      # no run before this one
        self.assertIsNone(kx.shrink_problem(0, 0))         # an account without subscribers
        self.assertIsNone(kx.shrink_problem(1866, 933))    # exactly half
        self.assertIsNone(kx.shrink_problem(1866, 1900))

    @unittest.skipIf(duckdb is None, "duckdb is not installed")
    def test_a_short_list_leaves_the_tables_as_they_were(self):
        tables = kx.extract(FakeClient(standard_replies()))
        emptied = dict(tables, subscribers=[], subscriber_tags=[])

        def run(folder, rows, *extra):
            said = io.StringIO()
            with mock.patch.object(kx, "read_api_key", return_value="k"), \
                 mock.patch.object(kx, "extract", return_value=rows), \
                 contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(said):
                code = kx.main(["--db", str(Path(folder) / "test.duckdb"), "--env", str(Path(folder) / ".env"),
                                "--data-dir", str(Path(folder) / "raw"), *extra])
            return code, said.getvalue()

        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "test.duckdb"
            self.assertIsNone(kx.previous_subscriber_count(db))                # no database yet
            self.assertEqual(run(folder, tables)[0], 0)                        # the first run loads
            self.assertEqual(kx.previous_subscriber_count(db), 2)

            code, said = run(folder, emptied)                                  # Kit returns nobody
            self.assertEqual(code, 1)
            self.assertIn("Kit returned 0 subscribers and the last run loaded 2", said)
            self.assertEqual(kx.previous_subscriber_count(db), 2)              # nothing was replaced

            self.assertEqual(run(folder, emptied, "--accept-fewer")[0], 0)     # the owner says it is right
            self.assertEqual(kx.previous_subscriber_count(db), 0)


if __name__ == "__main__":
    unittest.main()
