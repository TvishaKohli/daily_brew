import sqlite3
from flask import Flask, redirect, render_template_string, request, url_for
import support_backend

app = Flask(__name__)

HTML_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Daily Brew — Support Workbench</title>
  <style>
    :root {
      --bg: #f6f4f1;
      --card: #ffffff;
      --ink: #1f1b18;
      --muted: #6b625b;
      --border: #e5dfd7;
      --brand: #3b2314;
      --accent: #b45309;
      --red-bg: #fee2e2;
      --red-fg: #b91c1c;
      --green-bg: #dcfce7;
      --green-fg: #15803d;
      --blue-bg: #dbeafe;
      --blue-fg: #1d4ed8;
      --amber-bg: #fef3c7;
      --amber-fg: #b45309;
      --gray-bg: #f3f4f6;
      --gray-fg: #374151;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--ink);
      line-height: 1.45;
    }
    header {
      background: var(--brand);
      color: #fff;
      padding: 18px 24px;
      border-bottom: 3px solid var(--accent);
    }
    .wrap {
      max-width: 1120px;
      margin: 0 auto;
      padding: 0 20px;
    }
    .header-row {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
    }
    header h1 {
      margin: 0;
      font-size: 20px;
      font-weight: 700;
      letter-spacing: -0.01em;
    }
    header p {
      margin: 2px 0 0;
      font-size: 13px;
      color: #e7dcd2;
    }
    main {
      padding: 22px 0 48px;
    }
    .card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 18px 20px;
      margin-bottom: 18px;
      box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04);
    }
    .search-form {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
    }
    .search-form input[type="text"] {
      flex: 1;
      min-width: 240px;
      padding: 10px 14px;
      border: 1px solid #d1c7bc;
      border-radius: 8px;
      font-size: 15px;
    }
    .btn {
      display: inline-block;
      border: none;
      border-radius: 8px;
      padding: 10px 16px;
      font-size: 14px;
      font-weight: 600;
      cursor: pointer;
      text-decoration: none;
    }
    .btn-primary { background: var(--brand); color: #fff; }
    .btn-primary:hover { background: #4d2e1b; }
    .btn-secondary { background: #ede8e2; color: var(--ink); }
    .btn-resolve { background: #15803d; color: #fff; }
    .btn-resolve:hover { background: #166534; }
    .chips {
      margin-top: 12px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
      font-size: 13px;
      color: var(--muted);
    }
    .chip {
      display: inline-block;
      padding: 4px 10px;
      background: #f3ede6;
      border: 1px solid #ddd2c5;
      border-radius: 999px;
      color: var(--brand);
      text-decoration: none;
      font-weight: 500;
    }
    .chip:hover { background: #e8ddd0; }
    .banner {
      padding: 12px 16px;
      border-radius: 10px;
      margin-bottom: 16px;
      font-size: 14px;
      font-weight: 500;
    }
    .banner-success { background: var(--green-bg); color: var(--green-fg); border: 1px solid #bbf7d0; }
    .banner-warn { background: var(--red-bg); color: var(--red-fg); border: 1px solid #fecaca; }
    .badge {
      display: inline-block;
      padding: 3px 9px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 700;
      vertical-align: middle;
    }
    .badge-danger { background: var(--red-bg); color: var(--red-fg); border: 1px solid #fca5a5; }
    .status-packed { background: var(--amber-bg); color: var(--amber-fg); }
    .status-shipped { background: var(--blue-bg); color: var(--blue-fg); }
    .status-delivered { background: var(--green-bg); color: var(--green-fg); }
    .status-returned { background: var(--red-bg); color: var(--red-fg); }
    .channel-pill { background: var(--gray-bg); color: var(--gray-fg); text-transform: uppercase; }
    .customer-head {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 14px;
    }
    .customer-head h2 { margin: 0; font-size: 20px; }
    .meta { font-size: 13px; color: var(--muted); }
    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 14px;
    }
    th, td {
      text-align: left;
      padding: 10px 8px;
      border-bottom: 1px solid var(--border);
      vertical-align: top;
    }
    th {
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--muted);
    }
    .ticket-card {
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 16px;
      margin-bottom: 14px;
      background: #fcfbf9;
    }
    .ticket-top {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      gap: 8px;
      margin-bottom: 8px;
    }
    .ticket-msg {
      background: #fff;
      border-left: 3px solid var(--accent);
      padding: 10px 12px;
      margin: 8px 0 12px;
      border-radius: 4px;
      font-size: 14px;
    }
    .order-box {
      background: #f5f1ec;
      border-radius: 8px;
      padding: 10px 12px;
      margin-bottom: 12px;
      font-size: 13px;
    }
    textarea {
      width: 100%;
      min-height: 86px;
      padding: 10px 12px;
      border: 1px solid #d1c7bc;
      border-radius: 8px;
      font-family: inherit;
      font-size: 14px;
      resize: vertical;
      margin-bottom: 10px;
    }
    .section-title {
      margin: 0 0 14px;
      font-size: 17px;
      display: flex;
      align-items: center;
      justify-content: space-between;
    }
  </style>
</head>
<body>
  <header>
    <div class="wrap header-row">
      <div>
        <h1>Daily Brew — Customer Support Tool</h1>
        <p>Instant Customer 360 lookup, SLA delay alerts, and open ticket resolution</p>
      </div>
      {% if query %}
      <a class="btn btn-secondary" href="{{ url_for('index') }}">View All Open Tickets</a>
      {% endif %}
    </div>
  </header>

  <main class="wrap">
    <section class="card">
      <form class="search-form" method="get" action="{{ url_for('index') }}">
        <input type="text" name="q" value="{{ query }}" placeholder="Search by Phone (9876500011), Order ID (DB10231), or AWB (DL883201)..." autofocus>
        <button class="btn btn-primary" type="submit">Lookup Customer</button>
        {% if query %}
        <a class="btn btn-secondary" href="{{ url_for('index') }}">Clear</a>
        {% endif %}
      </form>
      <div class="chips">
        <span>Quick examples:</span>
        <a class="chip" href="{{ url_for('index', q='9876500011') }}">9876500011 (Asha R · Multi-Ticket)</a>
        <a class="chip" href="{{ url_for('index', q='DB10234') }}">DB10234 (Meera S · Returned)</a>
        <a class="chip" href="{{ url_for('index', q=sample_delayed_id) }}">{{ sample_delayed_id }} (Delayed &gt; 7 days)</a>
      </div>
    </section>

    {% if resolved_id %}
    <div class="banner banner-success">
      Ticket <strong>{{ resolved_id }}</strong> was marked resolved and your reply was saved to <code>orders.db</code>.
    </div>
    {% endif %}

    {% if query and not customer %}
    <div class="banner banner-warn">
      No customer, order ID, or AWB matched <strong>{{ query }}</strong>.
    </div>
    {% endif %}

    {% if customer %}
    <section class="card">
      <div class="customer-head">
        <div>
          <h2>
            {{ customer.customer_name }}
            {% if customer.has_multiple_open_tickets %}
            <span class="badge badge-danger">Multiple Open Tickets ({{ open_ticket_count }})</span>
            {% endif %}
            {% if customer.is_delayed %}
            <span class="badge badge-danger">Delayed &gt; 7 days</span>
            {% endif %}
          </h2>
          <div class="meta">
            Phone: <strong>{{ customer.customer_phone }}</strong> ·
            Total Orders: <strong>{{ customer.orders|length }}</strong> ·
            Open Tickets: <strong>{{ open_ticket_count }}</strong>
          </div>
        </div>
      </div>

      <h3 class="section-title">Orders (Newest First)</h3>
      <div style="overflow-x: auto;">
        <table>
          <thead>
            <tr>
              <th>Order ID</th>
              <th>Created At</th>
              <th>Items</th>
              <th>Total</th>
              <th>Courier</th>
              <th>AWB</th>
              <th>Pincode</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {% for order in customer.orders %}
            <tr>
              <td><strong>{{ order.order_id }}</strong></td>
              <td>{{ order.created_at }}</td>
              <td>{{ order.items }}</td>
              <td>₹{{ order.total }}</td>
              <td>{{ order.courier or '—' }}</td>
              <td>{{ order.awb or '—' }}</td>
              <td>{{ order.pincode }}</td>
              <td>
                <span class="badge status-{{ order.status }}">{{ order.status }}</span>
                {% if order.is_delayed %}
                <span class="badge badge-danger">Delayed &gt; 7 days</span>
                {% endif %}
              </td>
            </tr>
            {% endfor %}
          </tbody>
        </table>
      </div>
    </section>
    {% endif %}

    <section class="card">
      <div class="section-title">
        <span>
          {% if customer %}
            Open Tickets for {{ customer.customer_name }} ({{ open_tickets|length }})
          {% else %}
            Open Tickets Queue ({{ open_tickets|length }})
          {% endif %}
        </span>
      </div>

      {% if not open_tickets %}
        <p class="meta">No open tickets{% if customer %} for this customer{% endif %}.</p>
      {% endif %}

      {% for t in open_tickets %}
      <div class="ticket-card">
        <div class="ticket-top">
          <div>
            <strong>{{ t.ticket_id }}</strong> ·
            <a href="{{ url_for('index', q=t.customer_phone) }}" style="color: var(--brand); font-weight: 600;">{{ t.customer_name }}</a>
            <span class="meta">({{ t.customer_phone }})</span>
            <span class="badge channel-pill">{{ t.channel }}</span>
            {% if t.has_multiple_open_tickets %}
            <span class="badge badge-danger">Multiple Open Tickets</span>
            {% endif %}
          </div>
          <div class="meta">{{ t.created_at }}</div>
        </div>

        <div class="ticket-msg">{{ t.message }}</div>

        {% if t.latest_order %}
        <div class="order-box">
          <strong>Latest Order:</strong> {{ t.latest_order.order_id }} ·
          <span class="badge status-{{ t.latest_order.status }}">{{ t.latest_order.status }}</span>
          {% if t.latest_order.is_delayed %}
          <span class="badge badge-danger">Delayed &gt; 7 days</span>
          {% endif %}
          · {{ t.latest_order.items }} (₹{{ t.latest_order.total }}) ·
          Courier: {{ t.latest_order.courier or 'Pending' }} ·
          AWB: {{ t.latest_order.awb or 'Pending' }} ·
          Ordered: {{ t.latest_order.created_at }}
        </div>
        {% endif %}

        <form method="post" action="{{ url_for('resolve') }}">
          <input type="hidden" name="ticket_id" value="{{ t.ticket_id }}">
          <input type="hidden" name="q" value="{{ query }}">
          <label class="meta" for="reply-{{ t.ticket_id }}" style="display:block; margin-bottom:4px;">Suggested Reply (editable):</label>
          <textarea id="reply-{{ t.ticket_id }}" name="sent_reply">{{ t.suggested_reply }}</textarea>
          <button class="btn btn-resolve" type="submit">Send &amp; Resolve Ticket</button>
        </form>
      </div>
      {% endfor %}
    </section>
  </main>
</body>
</html>
"""


def _get_sample_delayed_order_id():
    try:
        with sqlite3.connect(support_backend.DB_FILE) as conn:
            row = conn.execute(
                "SELECT order_id FROM orders "
                "WHERE status = 'shipped' AND created_at < '2026-11-19T00:00:00' "
                "ORDER BY created_at ASC LIMIT 1"
            ).fetchone()
            if row:
                return row[0]
    except sqlite3.Error:
        pass
    return "DB10235"


@app.route("/", methods=["GET"])
def index():
    query = (request.args.get("q") or "").strip()
    resolved_id = (request.args.get("resolved") or "").strip()
    sample_delayed_id = _get_sample_delayed_order_id()

    customer = support_backend.lookup_customer(query) if query else None
    all_open = support_backend.get_open_tickets()

    if query:
        if customer:
            open_tickets = [
                t for t in all_open if t["customer_phone"] == customer["customer_phone"]
            ]
            open_ticket_count = sum(
                1 for t in customer["tickets"] if t["status"] == "open"
            )
        else:
            open_tickets = []
            open_ticket_count = 0
    else:
        open_tickets = all_open
        open_ticket_count = len(all_open)

    return render_template_string(
        HTML_TEMPLATE,
        query=query,
        resolved_id=resolved_id,
        sample_delayed_id=sample_delayed_id,
        customer=customer,
        open_tickets=open_tickets,
        open_ticket_count=open_ticket_count,
    )


@app.route("/resolve", methods=["POST"])
def resolve():
    ticket_id = request.form.get("ticket_id", "")
    sent_reply = request.form.get("sent_reply", "")
    query = (request.form.get("q") or "").strip()

    support_backend.resolve_ticket(ticket_id, sent_reply)
    return redirect(url_for("index", q=query or None, resolved=ticket_id))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
