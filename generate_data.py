import csv
import random
import sqlite3
from datetime import datetime, timedelta

RANDOM_SEED = 42
ORDERS_CSV = "orders.csv"
TICKETS_CSV = "tickets.csv"
DB_FILE = "orders.db"

ORDERS_HEADER = "order_id,customer_phone,customer_name,created_at,status,courier,awb,pincode,items,total"
SEED_ORDER_LINES = [
    'DB10231,9876500011,Asha R,2026-11-20T10:12:00,shipped,Delhivery,DL883201,560034,"Cold Brew 6-pack x1",540',
    'DB10232,9876500022,Rohit K,2026-11-21T14:40:00,delivered,BlueDart,BD772110,400050,"Beans 250g x2",798',
    'DB10233,9876500011,Asha R,2026-11-25T09:05:00,packed,,,560034,"Instant Coffee x3",747',
    'DB10234,9876500033,Meera S,2026-11-18T18:22:00,returned,Delhivery,DL883355,110017,"Cold Brew 6-pack x1",540',
]

TICKETS_HEADER = "ticket_id,customer_phone,created_at,channel,message,status"
SEED_TICKET_LINES = [
    'T501,9876500011,2026-11-26T11:00:00,whatsapp,"where is my order??",open',
    'T502,9876500033,2026-11-26T12:30:00,email,"I never got my coffee, refund please",open',
]

COURIERS = [
    ("Delhivery", "DL"),
    ("BlueDart", "BD"),
    ("XpressBees", "XB"),
    ("DTDC", "DT"),
]

SKUS = [
    ("Cold Brew 6-pack", 540),
    ("Cold Brew Bottle", 99),
    ("Beans 250g", 399),
    ("Instant Coffee", 249),
]

FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Krishna",
    "Ishaan", "Kabir", "Ananya", "Diya", "Saanvi", "Aadhya", "Kavya", "Priya",
    "Neha", "Sneha", "Pooja", "Riya", "Karthik", "Nikhil", "Siddharth", "Tanvi",
    "Shreya", "Varun", "Rohan", "Manish", "Deepak", "Swati", "Nandini", "Gaurav",
]

LAST_INITIALS = ["S", "K", "R", "M", "P", "V", "N", "B", "G", "T", "D", "J"]

PINCODES = [
    "560034", "560001", "560038", "400050", "400001", "400076",
    "110017", "110001", "110048", "500081", "500034", "600020",
    "600040", "411001", "411038", "700019", "380015", "302001",
]

TICKET_MESSAGES = [
    "where is my order??",
    "Tracking hasn't updated for 4 days",
    "Order is delayed, please check AWB status",
    "I never got my coffee, refund please",
    "One bottle in my cold brew pack was leaking",
    "Received wrong grind type for coffee beans",
    "Can you change my delivery pincode?",
    "Promo code BREW15 didn't apply on checkout",
    "Need invoice copy for my recent order",
    "Courier marked attempted delivery without calling",
]


def _build_customers(rng, count=220):
    customers = []
    used_phones = {"9876500011", "9876500022", "9876500033"}
    prefixes = ["98", "97", "96", "99", "91", "88", "87", "70"]
    while len(customers) < count:
        phone = rng.choice(prefixes) + "".join(str(rng.randint(0, 9)) for _ in range(8))
        if phone in used_phones:
            continue
        used_phones.add(phone)
        name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_INITIALS)}"
        pincode = rng.choice(PINCODES)
        customers.append((phone, name, pincode))
    return customers


def _format_ts(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def generate_orders(rng, customers):
    ref_end = datetime(2026, 11, 26, 10, 0, 0)
    rows = []

    for idx in range(10235, 11231):
        order_id = f"DB{idx}"
        phone, name, pincode = rng.choice(customers)

        # Ensure at least 20 delayed shipped orders older than 7 days before 2026-11-26
        if idx < 10255:
            status = "shipped"
            day = rng.randint(14, 18)
            dt = datetime(2026, 11, day, rng.randint(8, 21), rng.randint(0, 59), rng.randint(0, 59))
        else:
            status = rng.choices(
                ["delivered", "shipped", "packed", "returned"],
                weights=[55, 22, 16, 7],
                k=1,
            )[0]
            offset_hours = rng.randint(2, 14 * 24)
            dt = ref_end - timedelta(hours=offset_hours, minutes=rng.randint(0, 59))

        if status == "packed":
            courier = ""
            awb = ""
        else:
            courier, prefix = rng.choice(COURIERS)
            awb = f"{prefix}{100000 + idx}"

        sku_name, unit_price = rng.choice(SKUS)
        qty = rng.randint(1, 3)
        items = f"{sku_name} x{qty}"
        total = unit_price * qty

        rows.append([
            order_id,
            phone,
            name,
            _format_ts(dt),
            status,
            courier,
            awb,
            pincode,
            items,
            total,
        ])

    with open(ORDERS_CSV, "w", encoding="utf-8", newline="\n") as f:
        f.write(ORDERS_HEADER + "\n")
        for line in SEED_ORDER_LINES:
            f.write(line + "\n")
        writer = csv.writer(f, lineterminator="\n")
        writer.writerows(rows)


def generate_tickets(rng, customers):
    ref_end = datetime(2026, 11, 26, 18, 0, 0)
    rows = []

    # Repeat-open-ticket customers (6 customers with >= 2 open tickets each)
    repeat_phones = ["9876500011"] + [c[0] for c in customers[:5]]
    ticket_specs = []
    for phone in repeat_phones:
        open_count = 2 if phone != "9876500011" else 1  # Asha already has T501 open
        for _ in range(open_count):
            ticket_specs.append((phone, "open"))

    # Fill remaining tickets up to T540 (38 generated rows total: T503..T540)
    while len(ticket_specs) < 38:
        phone = rng.choice(customers)[0]
        status = rng.choices(["open", "closed"], weights=[55, 45], k=1)[0]
        ticket_specs.append((phone, status))

    for offset, (phone, status) in enumerate(ticket_specs):
        ticket_id = f"T{503 + offset}"
        channel = rng.choice(["whatsapp", "email"])
        message = rng.choice(TICKET_MESSAGES)
        dt = ref_end - timedelta(hours=rng.randint(1, 9 * 24), minutes=rng.randint(0, 59))
        rows.append([ticket_id, phone, _format_ts(dt), channel, message, status])

    with open(TICKETS_CSV, "w", encoding="utf-8", newline="\n") as f:
        f.write(TICKETS_HEADER + "\n")
        for line in SEED_TICKET_LINES:
            f.write(line + "\n")
        writer = csv.writer(f, lineterminator="\n")
        writer.writerows(rows)


def build_sqlite_db():
    conn = sqlite3.connect(DB_FILE)
    cur = conn.cursor()

    cur.execute("DROP TABLE IF EXISTS orders")
    cur.execute("DROP TABLE IF EXISTS tickets")

    cur.execute(
        """
        CREATE TABLE orders (
            order_id TEXT PRIMARY KEY,
            customer_phone TEXT NOT NULL,
            customer_name TEXT NOT NULL,
            created_at TEXT NOT NULL,
            status TEXT NOT NULL,
            courier TEXT,
            awb TEXT,
            pincode TEXT NOT NULL,
            items TEXT NOT NULL,
            total INTEGER NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE tickets (
            ticket_id TEXT PRIMARY KEY,
            customer_phone TEXT NOT NULL,
            created_at TEXT NOT NULL,
            channel TEXT NOT NULL,
            message TEXT NOT NULL,
            status TEXT NOT NULL
        )
        """
    )

    with open(ORDERS_CSV, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        order_tuples = [
            (
                r["order_id"],
                r["customer_phone"],
                r["customer_name"],
                r["created_at"],
                r["status"],
                r["courier"],
                r["awb"],
                r["pincode"],
                r["items"],
                int(r["total"]),
            )
            for r in reader
        ]
    cur.executemany(
        "INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        order_tuples,
    )

    with open(TICKETS_CSV, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        ticket_tuples = [
            (
                r["ticket_id"],
                r["customer_phone"],
                r["created_at"],
                r["channel"],
                r["message"],
                r["status"],
            )
            for r in reader
        ]
    cur.executemany(
        "INSERT INTO tickets VALUES (?, ?, ?, ?, ?, ?)",
        ticket_tuples,
    )

    cur.execute("CREATE INDEX idx_orders_customer_phone ON orders(customer_phone)")
    cur.execute("CREATE INDEX idx_orders_order_id ON orders(order_id)")
    cur.execute("CREATE INDEX idx_orders_awb ON orders(awb)")
    cur.execute("CREATE INDEX idx_tickets_customer_phone ON tickets(customer_phone)")

    conn.commit()
    return conn


def main():
    rng = random.Random(RANDOM_SEED)
    customers = _build_customers(rng)
    generate_orders(rng, customers)
    generate_tickets(rng, customers)

    conn = build_sqlite_db()
    cur = conn.cursor()

    orders_count = cur.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    tickets_count = cur.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
    delayed_count = cur.execute(
        "SELECT COUNT(*) FROM orders WHERE status = 'shipped' AND created_at < '2026-11-19T00:00:00'"
    ).fetchone()[0]
    repeat_customers = cur.execute(
        "SELECT COUNT(*) FROM (SELECT customer_phone FROM tickets WHERE status = 'open' GROUP BY customer_phone HAVING COUNT(*) >= 2)"
    ).fetchone()[0]

    print(f"orders rows: {orders_count}")
    print(f"tickets rows: {tickets_count}")
    print(f"delayed shipped orders (>7d before 2026-11-26): {delayed_count}")
    print(f"customers with >=2 open tickets: {repeat_customers}")

    print("\nSample query for Asha R (9876500011):")
    print("Orders:")
    for row in cur.execute(
        "SELECT order_id, created_at, status, courier, awb, items, total FROM orders WHERE customer_phone = ? ORDER BY created_at",
        ("9876500011",),
    ):
        print(" ", row)
    print("Tickets:")
    for row in cur.execute(
        "SELECT ticket_id, created_at, channel, message, status FROM tickets WHERE customer_phone = ? ORDER BY created_at",
        ("9876500011",),
    ):
        print(" ", row)

    conn.close()


if __name__ == "__main__":
    main()
