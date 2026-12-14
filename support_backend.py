from datetime import datetime
import sqlite3

DB_FILE = "orders.db"
REFERENCE_DATE = "2026-11-26T23:59:59"


def _get_connection(db_path=DB_FILE):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def _ensure_resolved_reply_column(conn):
    cols = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(tickets)").fetchall()
    }
    if "resolved_reply" not in cols:
        conn.execute("ALTER TABLE tickets ADD COLUMN resolved_reply TEXT")


def is_order_delayed(order, reference_date=REFERENCE_DATE):
    if not order or order.get("status") != "shipped":
        return False
    ref_dt = datetime.fromisoformat(reference_date)
    created_dt = datetime.fromisoformat(order["created_at"])
    return (ref_dt - created_dt).days > 7


def _resolve_customer_phone(conn, raw_query):
    cleaned = (raw_query or "").strip()
    if not cleaned:
        return None
    upper_q = cleaned.upper()

    # Use indexed columns on orders first: customer_phone, order_id, awb.
    row = conn.execute(
        "SELECT customer_phone FROM orders WHERE customer_phone = ? LIMIT 1",
        (cleaned,),
    ).fetchone()
    if row:
        return row["customer_phone"]

    row = conn.execute(
        "SELECT customer_phone FROM orders WHERE order_id = ? LIMIT 1",
        (upper_q,),
    ).fetchone()
    if row:
        return row["customer_phone"]

    row = conn.execute(
        "SELECT customer_phone FROM orders WHERE awb = ? LIMIT 1",
        (upper_q,),
    ).fetchone()
    if row:
        return row["customer_phone"]

    # Fallback: phone present in tickets only.
    row = conn.execute(
        "SELECT customer_phone FROM tickets WHERE customer_phone = ? LIMIT 1",
        (cleaned,),
    ).fetchone()
    return row["customer_phone"] if row else None


def _build_customer_profile(conn, customer_phone):
    order_rows = conn.execute(
        """
        SELECT order_id, customer_phone, customer_name, created_at, status,
               courier, awb, pincode, items, total
        FROM orders
        WHERE customer_phone = ?
        ORDER BY created_at DESC
        """,
        (customer_phone,),
    ).fetchall()

    orders = []
    for row in order_rows:
        order = dict(row)
        order["is_delayed"] = is_order_delayed(order)
        orders.append(order)

    ticket_rows = conn.execute(
        """
        SELECT ticket_id, customer_phone, created_at, channel, message, status
        FROM tickets
        WHERE customer_phone = ?
        ORDER BY created_at DESC
        """,
        (customer_phone,),
    ).fetchall()
    tickets = [dict(row) for row in ticket_rows]

    customer_name = orders[0]["customer_name"] if orders else "Customer"
    open_ticket_count = sum(1 for t in tickets if t["status"] == "open")

    return {
        "customer_name": customer_name,
        "customer_phone": customer_phone,
        "orders": orders,
        "tickets": tickets,
        "is_delayed": any(o["is_delayed"] for o in orders),
        "has_multiple_open_tickets": open_ticket_count > 1,
    }


def lookup_customer(query, db_path=DB_FILE):
    with _get_connection(db_path) as conn:
        customer_phone = _resolve_customer_phone(conn, query)
        if not customer_phone:
            return None
        return _build_customer_profile(conn, customer_phone)


def generate_suggested_reply(customer_name, latest_order, is_delayed):
    name = customer_name or "there"
    if not latest_order:
        return (
            f"Hi {name}, thanks for reaching out to Daily Brew! "
            "Could you please share your order number so our support team can check on this right away?"
        )

    order_id = latest_order.get("order_id", "")
    status = latest_order.get("status", "")
    courier = latest_order.get("courier") or "our courier partner"
    awb = latest_order.get("awb") or "pending"
    created_date = (latest_order.get("created_at") or "")[:10]

    if status == "packed":
        return (
            f"Hi {name}, thank you for your patience! Your order {order_id} is currently packed "
            "at our facility and will ship within 1–2 business days. We'll share your tracking details "
            "as soon as the courier picks it up."
        )

    if status == "shipped":
        if is_delayed:
            return (
                f"Hi {name}, we sincerely apologize for the delay on your order {order_id}, which has "
                f"been in transit for more than 7 days. It is shipped via {courier} (AWB: {awb}), and "
                "we have already escalated your shipment with our courier partner on priority for an "
                "urgent delivery update."
            )
        return (
            f"Hi {name}, your order {order_id} is on the way via {courier} (AWB: {awb}). "
            "Standard delivery typically takes 3–7 business days depending on your pin code. "
            "Please let us know if you need any further help!"
        )

    if status == "delivered":
        return (
            f"Hi {name}, your order {order_id} (AWB: {awb}, shipped {created_date}) is marked as delivered. "
            "If you haven't received it yet, please check with your neighbors or building security, "
            "and reply to us within 48 hours so we can investigate right away."
        )

    if status == "returned":
        return (
            f"Hi {name}, we see that your order {order_id} (AWB: {awb}) was returned in transit. "
            "We're really sorry for the inconvenience—would you prefer an immediate replacement "
            "shipment or a full refund to your original payment method?"
        )

    return (
        f"Hi {name}, thank you for contacting Daily Brew regarding order {order_id}. "
        "Our support team is reviewing your request and will update you shortly."
    )


def get_open_tickets(db_path=DB_FILE):
    with _get_connection(db_path) as conn:
        ticket_rows = conn.execute(
            """
            SELECT ticket_id, customer_phone, created_at, channel, message, status
            FROM tickets
            WHERE status = 'open'
            ORDER BY created_at DESC
            """
        ).fetchall()

        profile_cache = {}
        results = []
        for row in ticket_rows:
            ticket = dict(row)
            phone = ticket["customer_phone"]
            if phone not in profile_cache:
                profile_cache[phone] = _build_customer_profile(conn, phone)
            profile = profile_cache[phone]
            latest_order = profile["orders"][0] if profile["orders"] else None
            latest_delayed = latest_order["is_delayed"] if latest_order else False

            results.append(
                {
                    **ticket,
                    "customer_name": profile["customer_name"],
                    "latest_order": latest_order,
                    "orders_count": len(profile["orders"]),
                    "is_delayed": profile["is_delayed"],
                    "has_multiple_open_tickets": profile["has_multiple_open_tickets"],
                    "suggested_reply": generate_suggested_reply(
                        profile["customer_name"], latest_order, latest_delayed
                    ),
                }
            )
        return results


def resolve_ticket(ticket_id, sent_reply, db_path=DB_FILE):
    cleaned_id = (ticket_id or "").strip().upper()
    if not cleaned_id:
        return False
    with _get_connection(db_path) as conn:
        _ensure_resolved_reply_column(conn)
        cur = conn.execute(
            """
            UPDATE tickets
            SET status = 'resolved', resolved_reply = ?
            WHERE ticket_id = ?
            """,
            (sent_reply, cleaned_id),
        )
        conn.commit()
        return cur.rowcount > 0


if __name__ == "__main__":
    print("=== Lookup: Asha R (9876500011) ===")
    asha = lookup_customer("9876500011")
    asha_latest = asha["orders"][0]
    print(
        f"Customer: {asha['customer_name']} ({asha['customer_phone']}) | "
        f"orders={len(asha['orders'])} | tickets={len(asha['tickets'])} | "
        f"is_delayed={asha['is_delayed']} | has_multiple_open_tickets={asha['has_multiple_open_tickets']}"
    )
    print("Suggested reply:", generate_suggested_reply(asha["customer_name"], asha_latest, asha_latest["is_delayed"]))

    print("\n=== Lookup: Meera S (db10234) ===")
    meera = lookup_customer("  db10234 ")
    meera_latest = meera["orders"][0]
    print(
        f"Customer: {meera['customer_name']} ({meera['customer_phone']}) | "
        f"latest={meera_latest['order_id']} ({meera_latest['status']}, AWB={meera_latest['awb']}) | "
        f"is_delayed={meera['is_delayed']} | has_multiple_open_tickets={meera['has_multiple_open_tickets']}"
    )
    print("Suggested reply:", generate_suggested_reply(meera["customer_name"], meera_latest, meera_latest["is_delayed"]))

    print("\n=== Lookup: Delayed Shipped Order ===")
    with _get_connection() as conn:
        delayed_row = conn.execute(
            "SELECT order_id FROM orders WHERE status = 'shipped' AND created_at < '2026-11-19T00:00:00' LIMIT 1"
        ).fetchone()
    delayed_profile = lookup_customer(delayed_row["order_id"])
    delayed_order = next(o for o in delayed_profile["orders"] if o["order_id"] == delayed_row["order_id"])
    print(
        f"Customer: {delayed_profile['customer_name']} ({delayed_profile['customer_phone']}) | "
        f"order={delayed_order['order_id']} ({delayed_order['created_at']}, {delayed_order['courier']} {delayed_order['awb']}) | "
        f"is_delayed={delayed_order['is_delayed']}"
    )
    print("Suggested reply:", generate_suggested_reply(delayed_profile["customer_name"], delayed_order, delayed_order["is_delayed"]))
