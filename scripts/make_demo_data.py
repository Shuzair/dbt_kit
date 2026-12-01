"""Write the demo data in seeds/. Every row is made up; no Kit account is read.

The demo is a pretend newsletter followed for 60 days, from 1 September to 31 October 2026.
It already had 1,200 subscribers on the first day, sends one email every Tuesday and sells
three small digital products. The whole story is decided once from a fixed random seed:
who signs up and when, who leaves after which email, who buys. This script then writes the
account as an extract would have found it on one of those days.

    python scripts/make_demo_data.py            the last day (what is kept in git)
    python scripts/make_demo_data.py --day 20   the account as it was on day 20

The rates the story is built on are listed below, each with where it comes from, so the
numbers the models produce look like a real account's and not like a random one.

The files have the same columns as the raw tables the extractor loads, so the models
run the same way on demo data and on a real account. scripts/replay_demo.py plays all
60 days through the snapshot, one after the other.
"""
import argparse
import csv
import math
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "extract"))
from kit_extract import RAW_TABLES  # noqa: E402  (the column lists live in one place)

SEEDS = Path(__file__).resolve().parent.parent / "seeds"
START = datetime(2026, 9, 1)      # a Tuesday
DAYS = 60
EXTRACT_HOUR = 6                  # the pretend extract runs at 06:00 UTC each morning
EMAIL_HOUR = 14                   # the weekly email goes out on Tuesdays at 14:00 UTC
EXISTING = 1200                   # subscribers the account already had on the first day
EXISTING_DAYS = 240               # they had signed up over the eight months before

# Kit's own averages for its creators, read on 30 November 2026 at
# https://kit.com/resources/blog/email-marketing-stats (the page says: updated 24 July 2024).
OPEN_RATE = 0.44                  # "average email open rate of 44%"
CLICK_RATE = 0.037                # "average email click-through rate of 3.7%"
UNSUBSCRIBE_RATE = 0.005          # "average email unsubscribe rate is 0.5%", per email
SPAM_REPORT_RATE = 0.0001         # "average spam report rate is 0.01%"
DELIVERY_RATE = 0.998             # "system-wide email delivery rate is 99.8%"

# Assumptions. No published figure was found for these, so they are kept small and plain.
HARD_BOUNCE_SHARE = 0.5           # half of the emails that do not arrive are hard bounces
STARTS_INACTIVE = 0.02            # sign-ups that start in the state "inactive"
TURNS_ACTIVE = 0.7                # ... and the share of those that turn active within two days
BUYERS_AMONG_CLICKERS = 0.05      # people who click in an email and then buy something
BUYERS_AMONG_GUIDE_SIGNUPS = 0.03  # people who take the free guide and buy the starter pack
LEFT_BEFORE_START = 0.08          # existing subscribers who had already unsubscribed
BOUNCED_BEFORE_START = 0.01       # existing subscribers who had already bounced
SIGNUPS_ON_A_WEEKDAY = 11         # average new sign-ups a day, Monday to Friday
SIGNUPS_ON_A_WEEKEND_DAY = 6
BUSY_DAYS = (30, 31, 32)          # three days when the free guide was shared widely: four times the sign-ups
SALE_EMAIL = 6                    # the seventh email announces 20% off for a week
SALE_LIFT = 2                     # ... and twice as many of the people who click it buy

FORMS = [
    # id, name, type, share of sign-ups, where the form sits
    (101, "Demo newsletter page", "hosted", 0.45, "landing_page"),
    (102, "Demo blog footer form", "embed", 0.25, None),
    (103, "Demo free guide page", "hosted", 0.20, "landing_page"),
]
TAGS = [(201, "demo-newsletter"), (202, "demo-customer"), (203, "demo-guide")]
VISITS = [("twitter", "t.co"), ("linkedin", "www.linkedin.com"), ("youtube", "www.youtube.com"),
          (None, "www.google.com"), (None, None)]
PRODUCTS = [
    # the seller's id for the product (Kit calls it "pid"), name, price, share of purchases
    ("demo-starter-pack", "Demo starter pack", 9.0, 0.50),
    ("demo-workbook", "Demo workbook", 19.0, 0.35),
    ("demo-course", "Demo course", 49.0, 0.15),
]

_story = None


def stamp(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def extract_time(day):
    """When the pretend extract of day 1..60 ran."""
    return START + timedelta(days=day, hours=EXTRACT_HOUR)


def state_at(person, moment):
    """The state a subscriber was in at a moment."""
    state = person["first_state"]
    for changed_at, new_state in person["changes"]:
        if changed_at < moment:
            state = new_state
    return state


def make_story():
    """Everything that happens, decided once. The same every time it is called."""
    global _story
    if _story is None:
        _story = _make_story()
    return _story


def _make_story(seed=13):
    # The seed is fixed so the story is the same on every run. This one was picked because its
    # counts sit close to what the rates at the top of the file predict; other seeds give a
    # story of the same kind with slightly different numbers.
    source = random.Random(seed)

    def how_many(mean):
        """A whole number of events for a day that has `mean` of them on average."""
        limit, count, product = math.exp(-mean), 0, source.random()
        while product > limit:
            count += 1
            product *= source.random()
        return count

    def new_person(created, guide_share=None):
        shares = [(form, form[3]) for form in FORMS]
        if guide_share:   # on the busy days most sign-ups come through the free guide
            shares = [(form, guide_share if form[0] == 103 else (0.9 - guide_share) / 2) for form in FORMS]
        roll, form, edge = source.random(), None, 0.0
        for candidate, share in shares:
            edge += share
            if roll < edge:
                form = candidate
                break
        # About one sign-up in ten carries no source at all, as a real account can.
        utm_source, referrer_host = source.choice(VISITS) if form else (None, None)
        person = {"id": 0, "created": created, "form": form, "utm_source": utm_source,
                  "referrer_host": referrer_host, "first_state": "active", "changes": []}
        if source.random() < STARTS_INACTIVE:
            person["first_state"] = "inactive"
            if source.random() < TURNS_ACTIVE:
                person["changes"].append((created + timedelta(hours=source.uniform(1, 48)), "active"))
        return person

    people = []
    # The subscribers who were there before the first day.
    for _ in range(EXISTING):
        person = new_person(START - timedelta(minutes=source.randrange(1, EXISTING_DAYS * 24 * 60)))
        fate = source.random()
        if fate < LEFT_BEFORE_START:
            left = person["created"] + (START - person["created"]) * source.uniform(0.05, 0.95)
            person["changes"].append((left, "cancelled"))
        elif fate < LEFT_BEFORE_START + BOUNCED_BEFORE_START:
            person["first_state"], person["changes"] = "bounced", []
        people.append(person)
    # The sign-ups of the 60 days.
    for day in range(DAYS):
        date = START + timedelta(days=day)
        mean = SIGNUPS_ON_A_WEEKDAY if date.weekday() < 5 else SIGNUPS_ON_A_WEEKEND_DAY
        busy = day in BUSY_DAYS
        for _ in range(how_many(mean * 4 if busy else mean)):
            created = date + timedelta(minutes=source.randrange(24 * 60))
            people.append(new_person(created, guide_share=0.8 if busy else None))
    people.sort(key=lambda person: person["created"])
    for number, person in enumerate(people):
        person["id"] = 1001 + number
        person["changes"].sort()

    purchases = []

    def buy(person, bought, product=None, sale=False):
        """One purchase of one product. Without a product, one is picked by its share of purchases."""
        if product is None:
            roll, edge = source.random(), 0.0
            for product in PRODUCTS:
                edge += product[3]
                if roll < edge:
                    break
        price = product[2]
        discount = round(price * 0.2, 2) if sale and source.random() < 0.7 else 0.0
        purchases.append({"subscriber_id": person["id"], "bought": bought, "product": product,
                          "subtotal": price, "discount": discount, "total": round(price - discount, 2)})

    # People who take the free guide are offered the starter pack straight away.
    for person in people:
        if person["created"] >= START and person["form"] and person["form"][0] == 103 \
                and person["first_state"] == "active" and source.random() < BUYERS_AMONG_GUIDE_SIGNUPS:
            buy(person, person["created"] + timedelta(minutes=source.randrange(10, 48 * 60)), product=PRODUCTS[0])

    # One email every Tuesday. Each one is opened, clicked, and makes a few people leave or buy.
    broadcasts = []
    undelivered_that_bounce = (1 - DELIVERY_RATE) * HARD_BOUNCE_SHARE
    for number in range(9):
        sent = START + timedelta(days=7 * number, hours=EMAIL_HOUR)
        recipients = [person for person in people
                      if person["created"] < sent and state_at(person, sent) == "active"]
        leavers = []
        for person in recipients:
            roll = source.random()
            if roll < UNSUBSCRIBE_RATE:
                change = (sent + timedelta(hours=min(source.expovariate(1 / 10), 140)), "cancelled")
            elif roll < UNSUBSCRIBE_RATE + SPAM_REPORT_RATE:
                change = (sent + timedelta(hours=min(source.expovariate(1 / 4), 140)), "complained")
            elif roll < UNSUBSCRIBE_RATE + SPAM_REPORT_RATE + undelivered_that_bounce:
                change = (sent + timedelta(minutes=source.randrange(1, 30)), "bounced")
            else:
                continue
            person["changes"].append(change)
            person["changes"].sort()
            leavers.append(change)

        count = len(recipients)
        opened = round(count * min(max(source.gauss(OPEN_RATE, 0.03), 0.34), 0.54))
        clickers = round(count * min(max(source.gauss(CLICK_RATE, 0.008), 0.015), 0.065))
        broadcasts.append({
            "id": 301 + number, "subject": f"Demo issue {number + 1}", "created": sent - timedelta(days=2),
            "sent": sent, "is_draft": False, "recipients": count, "opened": opened, "clickers": clickers,
            "total_clicks": round(clickers * source.uniform(1.2, 1.6)),
            "unsubscribed_at": sorted(when for when, state in leavers if state == "cancelled"),
        })

        # Some of the people who clicked buy. Someone who bought before is more likely to buy again.
        stayed = [person for person in recipients if state_at(person, sent + timedelta(days=7)) == "active"]
        earlier_buyers = {purchase["subscriber_id"] for purchase in purchases}
        weights = [10 if person["id"] in earlier_buyers else 1 for person in stayed]
        buy_rate = BUYERS_AMONG_CLICKERS * (SALE_LIFT if number == SALE_EMAIL else 1)
        buyers = sum(1 for _ in range(clickers) if source.random() < buy_rate)
        for person in source.choices(stayed, weights=weights, k=buyers):
            bought = sent + timedelta(hours=min(source.expovariate(1 / 8), 72))
            buy(person, bought, sale=(number == SALE_EMAIL))

    # One draft, and one email scheduled for after the 60 days: neither is sent in the story.
    broadcasts.append({"id": 310, "subject": "Demo issue 10", "created": START + timedelta(days=58),
                       "sent": None, "is_draft": True})
    broadcasts.append({"id": 311, "subject": "Demo issue 11", "created": START + timedelta(days=58),
                       "sent": START + timedelta(days=63, hours=EMAIL_HOUR), "is_draft": False})

    purchases.sort(key=lambda purchase: purchase["bought"])
    for number, purchase in enumerate(purchases):
        purchase["id"] = 401 + number
    return people, broadcasts, purchases, state_at


def _stats_at(broadcast, moment):
    """An email's numbers as Kit would show them at a moment: opens and clicks keep coming in for a few days."""
    hours = (moment - broadcast["sent"]).total_seconds() / 3600
    share = 1.0 if hours >= 120 else 1 - math.exp(-hours / 9)
    recipients = broadcast["recipients"]
    opened, clickers = round(broadcast["opened"] * share), round(broadcast["clickers"] * share)
    unsubscribes = sum(1 for when in broadcast["unsubscribed_at"] if when < moment)
    return {
        "recipients": recipients, "emails_opened": opened,
        "total_clicks": round(broadcast["total_clicks"] * share), "unsubscribes": unsubscribes,
        # Kit reports rates as percentages (0 to 100).
        "open_rate": round(100 * opened / recipients, 2),
        "click_rate": round(100 * clickers / recipients, 2),
        "unsubscribe_rate": round(100 * unsubscribes / recipients, 2),
    }


def build_tables(day=DAYS):
    """The account as the extract of the given day would have found it."""
    moment = extract_time(day)
    people, broadcasts, purchases, _ = make_story()

    subscriber_rows, tag_rows, seen_tags = [], [], set()

    def tag(subscriber_id, tag_id):
        if (subscriber_id, tag_id) not in seen_tags:
            seen_tags.add((subscriber_id, tag_id))
            tag_rows.append({"subscriber_id": subscriber_id, "tag_id": tag_id})

    for person in people:
        if person["created"] >= moment:
            continue  # has not signed up yet
        state = state_at(person, moment)
        left = [when for when, new_state in person["changes"] if new_state == "cancelled" and when < moment]
        form = person["form"]
        subscriber_rows.append({
            "id": person["id"], "state": state, "created_at": stamp(person["created"]),
            # Kit gives the time of leaving only for a subscriber who is cancelled.
            "canceled_at": stamp(left[-1]) if state == "cancelled" else None,
            "source_type": "form_subscription" if form else None,
            "source_name": form[1] if form else None,
            "source_mechanism": form[4] if form else None,
            "source_mechanism_id": None,
            "referrer_host": person["referrer_host"],
            "utm_source": person["utm_source"],
            "utm_medium": "social" if person["utm_source"] else None,
            "utm_campaign": None,
        })
        if form:
            tag(person["id"], 203 if form[0] == 103 else 201)

    purchase_rows, product_rows = [], []
    for purchase in purchases:
        if purchase["bought"] >= moment:
            continue  # has not happened yet
        purchase_rows.append({
            "id": purchase["id"], "subscriber_id": purchase["subscriber_id"], "status": "paid",
            "source": "demo", "currency": "USD", "transaction_time": stamp(purchase["bought"]),
            "subtotal": purchase["subtotal"], "discount": purchase["discount"], "tax": 0.0,
            "total": purchase["total"],
        })
        # In the demo every purchase holds one product, bought once. Kit allows several.
        product_id, name, price, _ = purchase["product"]
        product_rows.append({
            "purchase_id": purchase["id"], "lid": f"demo-line-{purchase['id']}-1", "pid": product_id,
            "name": name, "sku": None, "unit_price": price, "quantity": 1,
        })
        tag(purchase["subscriber_id"], 202)

    broadcast_rows, stats_rows = [], []
    for broadcast in broadcasts:
        if broadcast["created"] >= moment:
            continue  # has not been written yet
        was_sent = broadcast["sent"] is not None and broadcast["sent"] < moment
        status = "draft" if broadcast["is_draft"] else "completed" if was_sent else "scheduled"
        broadcast_rows.append({
            "id": broadcast["id"], "publication_id": broadcast["id"], "subject": broadcast["subject"],
            "status": status, "public": was_sent, "created_at": stamp(broadcast["created"]),
            "send_at": stamp(broadcast["sent"]) if broadcast["sent"] else None,
            "published_at": stamp(broadcast["sent"]) if was_sent else None,
        })
        numbers = _stats_at(broadcast, moment) if was_sent else {
            "recipients": 0, "emails_opened": 0, "total_clicks": 0, "unsubscribes": 0,
            "open_rate": 0.0, "click_rate": 0.0, "unsubscribe_rate": 0.0,
        }
        stats_rows.append(dict(numbers, broadcast_id=broadcast["id"], show_total_clicks=was_sent,
                               status=status, progress=100.0 if was_sent else 0.0,
                               open_tracking_disabled=False, click_tracking_disabled=False))

    before = START - timedelta(days=EXISTING_DAYS + 10)
    return {
        "subscribers": subscriber_rows,
        "subscriber_tags": tag_rows,
        "forms": [{"id": form[0], "name": form[1], "type": form[2], "format": None, "archived": False,
                   "created_at": stamp(before)} for form in FORMS],
        "tags": [{"id": tag_id, "name": name, "created_at": stamp(before)} for tag_id, name in TAGS],
        "broadcasts": broadcast_rows,
        "broadcast_stats": stats_rows,
        "purchases": purchase_rows,
        "purchase_products": product_rows,
    }


def write_seeds(day=DAYS, quiet=False):
    """Write one CSV file per table into seeds/, as of the given day."""
    SEEDS.mkdir(exist_ok=True)
    loaded_at = extract_time(day).strftime("%Y-%m-%d %H:%M:%S")
    for table, rows in build_tables(day).items():
        columns = [column for column, _ in RAW_TABLES[table]] + ["_loaded_at"]
        path = SEEDS / f"demo_{table}.csv"
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n")
            writer.writeheader()
            for row in rows:
                line = dict(row, _loaded_at=loaded_at)
                writer.writerow({key: _cell(value) for key, value in line.items()})
        if not quiet:
            print(f"{path.name}: {len(rows)} rows")


def _cell(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value).lower()
    return value


def main():
    parser = argparse.ArgumentParser(description="Write the demo data as of one of the 60 demo days.")
    parser.add_argument("--day", type=int, default=DAYS, choices=range(1, DAYS + 1), metavar=f"1..{DAYS}")
    args = parser.parse_args()
    write_seeds(args.day)


if __name__ == "__main__":
    main()
