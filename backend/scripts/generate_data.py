"""Grow the assignment's sample data into ~1,000 orders and a matching tickets file.

Deterministic: the same seed always produces byte-identical CSVs.
All names and phone numbers are fictional; generated phones use the 90000xxxxx range.

Usage (from backend/):  python -m scripts.generate_data [--orders 1000] [--seed 20261126]
"""

import argparse
import csv
import random
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from app.core.config import REPO_ROOT

DEFAULT_SEED = 20261126
SNAPSHOT_AT = datetime(2026, 11, 27, 18, 0)  # dataset "export time"; see README
HISTORY_START = datetime(2026, 8, 1, 8, 0)
FREE_SHIPPING_THRESHOLD = 499
SHIPPING_FEE = 49

ORDER_FIELDS = [
    "order_id", "customer_phone", "customer_name", "created_at", "status",
    "courier", "awb", "pincode", "items", "total",
]  # fmt: skip
TICKET_FIELDS = ["ticket_id", "customer_phone", "created_at", "channel", "message", "status"]
SHIPMENT_FIELDS = ["order_id", "shipped_at", "source"]
SHIPMENT_SEED_OFFSET = 1

ORIGINAL_ORDERS = [
    ["DB10231", "9876500011", "Asha R", "2026-11-20T10:12:00", "shipped", "Delhivery", "DL883201", "560034", "Cold Brew 6-pack x1", "540"],
    ["DB10232", "9876500022", "Rohit K", "2026-11-21T14:40:00", "delivered", "BlueDart", "BD772110", "400050", "Beans 250g x2", "798"],
    ["DB10233", "9876500011", "Asha R", "2026-11-25T09:05:00", "packed", "", "", "560034", "Instant Coffee x3", "747"],
    ["DB10234", "9876500033", "Meera S", "2026-11-18T18:22:00", "returned", "Delhivery", "DL883355", "110017", "Cold Brew 6-pack x1", "540"],
]  # fmt: skip
ORIGINAL_TICKETS = [
    ["T501", "9876500011", "2026-11-26T11:00:00", "whatsapp", "where is my order??", "open"],
    ["T502", "9876500033", "2026-11-26T12:30:00", "email", "I never got my coffee, refund please", "open"],
]  # fmt: skip

PRODUCTS = {
    "Cold Brew 6-pack": 540,
    "Hazelnut Cold Brew 6-pack": 600,
    "Beans 250g": 399,
    "Instant Coffee": 249,
}
COURIERS = {"Delhivery": "DL", "BlueDart": "BD", "Ecom Express": "EE", "XpressBees": "XB"}
FIRST_NAMES = [
    "Aarav", "Aditi", "Akash", "Ananya", "Arjun", "Divya", "Farhan", "Gauri", "Harsh", "Isha",
    "Jay", "Kavya", "Kiran", "Lakshmi", "Manish", "Neha", "Nikhil", "Pooja", "Pranav", "Priya",
    "Rahul", "Riya", "Sahil", "Sana", "Sneha", "Tanvi", "Uday", "Varun", "Vidya", "Zoya",
]  # fmt: skip
PINCODES = [
    "110017", "110092", "122002", "201301", "302017", "380015", "382010", "400050", "400076",
    "411045", "452010", "500081", "560034", "560102", "600040", "641004", "682020", "700091",
]  # fmt: skip
TICKET_MESSAGES = {
    "packed": ["when will my order ship?", "order kab dispatch hoga?", "Can I still change my address?"],
    "shipped": ["where is my order??", "tracking not updating", "order kab aayega?", "It's been a week, still not here"],
    "delivered": ["Shows delivered but I didn't get it", "received a leaking bottle", "wrong item delivered"],
    "returned": ["I never got my coffee, refund please", "when will I get my refund?", "refund status?"],
    None: ["I want to know about my order", "do you deliver to my pincode?"],
}  # fmt: skip
CHANNELS = ["whatsapp", "email", "instagram", "phone"]


@dataclass(frozen=True)
class Customer:
    phone: str
    name: str
    pincode: str


def _status_for_age(rng: random.Random, age_days: float) -> str:
    if age_days < 3:
        return rng.choices(["packed", "shipped"], [0.7, 0.3])[0]
    if age_days < 8:
        return rng.choices(["packed", "shipped", "delivered"], [0.05, 0.65, 0.30])[0]
    # ~7% of old orders are still "shipped": these are the delayed shipments to flag.
    return rng.choices(["shipped", "delivered", "returned"], [0.07, 0.85, 0.08])[0]


def _items(rng: random.Random) -> tuple[str, int]:
    names = rng.sample(list(PRODUCTS), k=rng.choices([1, 2], [0.75, 0.25])[0])
    parts, subtotal = [], 0
    for name in names:
        qty = rng.choices([1, 2, 3], [0.7, 0.2, 0.1])[0]
        parts.append(f"{name} x{qty}")
        subtotal += PRODUCTS[name] * qty
    total = subtotal if subtotal >= FREE_SHIPPING_THRESHOLD else subtotal + SHIPPING_FEE
    return ", ".join(parts), total


def _make_customers(rng: random.Random, count: int) -> list[Customer]:
    return [
        Customer(
            phone=f"90000{i:05d}",
            name=f"{rng.choice(FIRST_NAMES)} {chr(rng.randint(65, 90))}",
            pincode=rng.choice(PINCODES),
        )
        for i in range(1, count + 1)
    ]


def generate_orders(rng: random.Random, target: int) -> list[list[str]]:
    originals = {row[1]: Customer(row[1], row[2], row[7]) for row in ORIGINAL_ORDERS}
    customers = _make_customers(rng, 380)
    used_awbs = {row[6] for row in ORIGINAL_ORDERS if row[6]}

    plans: list[tuple[datetime, Customer]] = []
    # Older history for the original customers, strictly before their sample orders so
    # the original records remain each customer's latest order.
    for phone, latest_before in [
        ("9876500011", datetime(2026, 11, 20)),
        ("9876500022", datetime(2026, 11, 21)),
        ("9876500033", datetime(2026, 11, 18)),
    ]:
        for _ in range(2):
            span = (latest_before - HISTORY_START).total_seconds()
            plans.append(
                (HISTORY_START + timedelta(seconds=rng.uniform(0, span)), originals[phone])
            )

    span_total = (SNAPSHOT_AT - HISTORY_START).total_seconds()
    # Bounded skew: a mix of one-off and repeat customers without any single customer
    # dominating the dataset (an unbounded Pareto weight gave one customer 400+ orders).
    weights = [rng.choice([1, 1, 1, 2, 3, 5]) for _ in customers]
    while len(plans) < target - len(ORIGINAL_ORDERS):
        created = HISTORY_START + timedelta(seconds=rng.uniform(0, span_total))
        plans.append((created.replace(microsecond=0), rng.choices(customers, weights)[0]))

    plans.sort(key=lambda p: p[0])
    rows: list[list[str]] = []
    for seq, (created, cust) in enumerate(plans):
        created = created.replace(second=0, microsecond=0)
        status = _status_for_age(rng, (SNAPSHOT_AT - created).total_seconds() / 86400)
        courier = awb = ""
        if status != "packed":
            courier = rng.choice(list(COURIERS))
            awb = _unique_awb(rng, COURIERS[courier], used_awbs)
            if status == "shipped":
                gap = rng.random()
                if gap < 0.04:  # data-quality gap: courier and AWB never synced
                    courier = awb = ""
                elif gap < 0.10:  # courier assigned, AWB missing
                    awb = ""
        items, total = _items(rng)
        rows.append([
            f"DB{10235 + seq}", cust.phone, cust.name, created.isoformat(), status,
            courier, awb, cust.pincode, items, str(total),
        ])  # fmt: skip
    return [list(r) for r in ORIGINAL_ORDERS] + rows


def _unique_awb(rng: random.Random, prefix: str, used: set[str]) -> str:
    while True:
        awb = f"{prefix}{rng.randint(100000, 999999)}"
        if awb not in used:
            used.add(awb)
            return awb


def generate_tickets(rng: random.Random, orders: list[list[str]]) -> list[list[str]]:
    latest_status: dict[str, str] = {}
    for row in sorted(orders, key=lambda r: r[3]):
        latest_status[row[1]] = row[4]
    phones = sorted(p for p in latest_status if not p.startswith("98765"))
    rng.shuffle(phones)

    tickets: list[list[str]] = [list(t) for t in ORIGINAL_TICKETS]
    # Asha follows up on WhatsApp: gives the original data a multiple-open-tickets case.
    tickets.append(
        [
            "T503",
            "9876500011",
            "2026-11-27T09:15:00",
            "whatsapp",
            "any update?? its been days",
            "open",
        ]
    )
    window_start = datetime(2026, 11, 1, 9, 0)
    window = (SNAPSHOT_AT - window_start).total_seconds()

    def add(phone: str, status: str, msg_key: str | None) -> None:
        created = window_start + timedelta(seconds=rng.uniform(0, window))
        tickets.append([
            "", phone, created.replace(second=0, microsecond=0).isoformat(),
            rng.choice(CHANNELS), rng.choice(TICKET_MESSAGES[msg_key]), status,
        ])  # fmt: skip

    for phone in phones[:90]:  # single ticket, mix of open/closed
        add(phone, rng.choices(["open", "closed"], [0.55, 0.45])[0], latest_status[phone])
    for phone in phones[90:108]:  # repeat chasers: 2-3 open tickets
        for _ in range(rng.choice([2, 3])):
            add(phone, "open", latest_status[phone])
    for phone in phones[108:116]:  # one open plus closed history (must NOT be flagged)
        add(phone, "open", latest_status[phone])
        for _ in range(rng.choice([1, 2])):
            add(phone, "closed", latest_status[phone])
    for i in range(6):  # numbers with no orders on file
        add(f"90009{i:05d}", "open", None)

    generated = sorted(tickets[3:], key=lambda t: t[2])
    for n, ticket in enumerate(generated, start=504):
        ticket[0] = f"T{n}"
    return tickets[:3] + generated


def generate_shipment_events(rng: random.Random, orders: list[list[str]]) -> list[list[str]]:
    """Generated dispatch times (NOT courier data) for the delayed-shipment rule.

    Uses its own random stream so orders.csv and tickets.csv stay byte-identical. The four
    original sample orders get no event: the brief never gave their dispatch dates.
    Mostly dispatched 3-48 h after creation; some "shipped" orders were dispatched days late
    (old orders that are NOT yet 7 days in transit); a few have no event at all.
    """
    originals = {row[0] for row in ORIGINAL_ORDERS}
    events: list[list[str]] = []
    for order_id, _, _, created_raw, status, courier, *_ in orders:
        if order_id in originals or status == "packed" or not courier:
            continue
        if status == "shipped" and rng.random() < 0.05:
            continue  # dispatch never recorded
        created = datetime.fromisoformat(created_raw)
        room = (SNAPSHOT_AT - created).total_seconds()
        if status == "shipped" and rng.random() < 0.2:
            delay = rng.uniform(3 * 86400, 9 * 86400)  # dispatched late
        else:
            delay = rng.uniform(3 * 3600, 48 * 3600)
        delay = min(delay, room * rng.uniform(0.3, 0.9))
        shipped = (created + timedelta(seconds=delay)).replace(second=0, microsecond=0)
        shipped = max(shipped, created)
        events.append([order_id, shipped.isoformat(), "generated_fixture"])
    return events


def write_csv(path: Path, header: list[str], rows: list[list[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def generate(out_dir: Path, target_orders: int = 1000, seed: int = DEFAULT_SEED) -> tuple[int, int]:
    rng = random.Random(seed)
    orders = generate_orders(rng, target_orders)
    tickets = generate_tickets(rng, orders)
    write_csv(out_dir / "orders.csv", ORDER_FIELDS, orders)
    write_csv(out_dir / "tickets.csv", TICKET_FIELDS, tickets)
    events = generate_shipment_events(random.Random(seed + SHIPMENT_SEED_OFFSET), orders)
    write_csv(out_dir / "shipment_events.csv", SHIPMENT_FIELDS, events)
    return len(orders), len(tickets)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--orders", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "data")
    args = parser.parse_args()
    n_orders, n_tickets = generate(args.out, args.orders, args.seed)
    print(f"wrote {n_orders} orders and {n_tickets} tickets to {args.out}")


if __name__ == "__main__":
    main()
