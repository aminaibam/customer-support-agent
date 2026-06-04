"""
Database setup: creates SQLite DB with synthetic customer data.
Run once: python -m app.database.seed_data
"""
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent.parent.parent / "data" / "customer_support.db"


def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.executescript("""
    CREATE TABLE IF NOT EXISTS customers (
        id          INTEGER PRIMARY KEY,
        name        TEXT NOT NULL,
        email       TEXT UNIQUE NOT NULL,
        phone       TEXT,
        tier        TEXT DEFAULT 'standard',   -- standard | premium | enterprise
        country     TEXT DEFAULT 'Canada',
        created_at  TEXT DEFAULT (date('now'))
    );

    CREATE TABLE IF NOT EXISTS products (
        id          INTEGER PRIMARY KEY,
        name        TEXT NOT NULL,
        category    TEXT,
        price       REAL
    );

    CREATE TABLE IF NOT EXISTS support_tickets (
        id              INTEGER PRIMARY KEY,
        customer_id     INTEGER REFERENCES customers(id),
        product_id      INTEGER REFERENCES products(id),
        title           TEXT NOT NULL,
        description     TEXT,
        status          TEXT DEFAULT 'open',   -- open | in_progress | resolved | closed
        priority        TEXT DEFAULT 'medium', -- low | medium | high | critical
        created_at      TEXT DEFAULT (datetime('now')),
        resolved_at     TEXT,
        agent_notes     TEXT
    );

    CREATE TABLE IF NOT EXISTS orders (
        id          INTEGER PRIMARY KEY,
        customer_id INTEGER REFERENCES customers(id),
        product_id  INTEGER REFERENCES products(id),
        quantity    INTEGER DEFAULT 1,
        total       REAL,
        status      TEXT DEFAULT 'delivered',  -- pending | shipped | delivered | returned
        order_date  TEXT DEFAULT (date('now'))
    );
    """)

    # --- Customers ---
    customers = [
        (1, "Ema Kowalski",      "ema.kowalski@email.com",      "+1-514-555-0101", "premium",    "Canada"),
        (2, "Marc Dubois",       "marc.dubois@email.com",        "+1-418-555-0202", "standard",   "Canada"),
        (3, "Aisha Ndiaye",      "aisha.ndiaye@email.com",       "+1-438-555-0303", "enterprise", "Canada"),
        (4, "Liam Chen",         "liam.chen@email.com",          "+1-647-555-0404", "standard",   "Canada"),
        (5, "Sophie Tremblay",   "sophie.tremblay@email.com",    "+1-514-555-0505", "premium",    "Canada"),
        (6, "Raj Patel",         "raj.patel@email.com",          "+1-416-555-0606", "standard",   "Canada"),
        (7, "Laura Martinez",    "laura.martinez@email.com",     "+1-604-555-0707", "enterprise", "Canada"),
        (8, "Kevin O'Brien",     "kevin.obrien@email.com",       "+1-902-555-0808", "standard",   "Canada"),
    ]
    cur.executemany(
        "INSERT OR IGNORE INTO customers (id, name, email, phone, tier, country) VALUES (?,?,?,?,?,?)",
        customers
    )

    # --- Products ---
    products = [
        (1, "CloudSync Pro",        "Software",  49.99),
        (2, "DataVault Enterprise", "Software", 199.99),
        (3, "SmartRouter X1",       "Hardware",  89.99),
        (4, "SecurePass Manager",   "Software",  29.99),
        (5, "DevOps Toolkit",       "Software",  79.99),
    ]
    cur.executemany(
        "INSERT OR IGNORE INTO products (id, name, category, price) VALUES (?,?,?,?)",
        products
    )

    # --- Support tickets ---
    tickets = [
        (1,  1, 1, "Cannot sync files after update",
         "After updating CloudSync Pro to v3.2, files no longer sync automatically.",
         "resolved", "high",   "2024-11-10 09:15:00", "2024-11-11 14:30:00",
         "Issue was a permission bug in v3.2. Resolved after rollback and re-update."),

        (2,  1, 3, "Router drops connection every night",
         "SmartRouter X1 disconnects around 2am and requires manual reboot.",
         "in_progress", "critical", "2024-12-01 22:00:00", None,
         "Firmware update scheduled. Customer notified."),

        (3,  2, 4, "Forgot master password",
         "Marc cannot access his SecurePass vault after forgetting the master password.",
         "resolved", "high",   "2024-10-05 11:00:00", "2024-10-05 13:45:00",
         "Account reset via verified email. New 2FA enabled."),

        (4,  3, 2, "Bulk user import failing",
         "CSV import of 5000 users returns a 500 error in DataVault Enterprise.",
         "open", "critical", "2024-12-15 08:00:00", None,
         "Engineering team investigating. Workaround: batches of 500."),

        (5,  3, 2, "SSO integration not working with Okta",
         "SAML assertion fails when redirected from Okta.",
         "resolved", "high",   "2024-11-20 15:00:00", "2024-11-22 10:00:00",
         "Missing attribute mapping in Okta config. Documentation updated."),

        (6,  4, 1, "Billing shows wrong amount",
         "Liam was charged $99.98 instead of $49.99 for a single CloudSync Pro license.",
         "resolved", "medium", "2024-09-15 10:00:00", "2024-09-16 09:00:00",
         "Duplicate charge due to payment retry bug. Refund issued."),

        (7,  5, 5, "DevOps Toolkit CI pipeline broken",
         "GitHub Actions integration stopped triggering builds after OAuth token rotation.",
         "in_progress", "high", "2024-12-18 14:00:00", None,
         "New token scopes documented. Customer re-authorizing."),

        (8,  6, 3, "SmartRouter X1 overheating",
         "Device gets very hot after 2 hours of use. Concerned about safety.",
         "resolved", "high",   "2024-10-28 16:00:00", "2024-10-30 11:00:00",
         "Hardware replacement shipped. RMA approved."),

        (9,  7, 2, "API rate limits too low for enterprise use",
         "Current 1000 req/min cap is blocking production workflows.",
         "open", "medium", "2024-12-20 09:00:00", None,
         "Sales team looped in for enterprise tier negotiation."),

        (10, 8, 4, "SecurePass not autofilling on Firefox",
         "Browser extension fails to autofill on Firefox 121.",
         "resolved", "low",    "2024-11-30 12:00:00", "2024-12-01 15:00:00",
         "Firefox manifest v3 incompatibility fixed in extension v2.1.4."),
    ]
    cur.executemany(
        """INSERT OR IGNORE INTO support_tickets
           (id, customer_id, product_id, title, description, status, priority,
            created_at, resolved_at, agent_notes)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        tickets
    )

    # --- Orders ---
    orders = [
        (1,  1, 1, 1,  49.99, "delivered", "2024-08-01"),
        (2,  1, 3, 1,  89.99, "delivered", "2024-09-15"),
        (3,  2, 4, 1,  29.99, "delivered", "2024-07-20"),
        (4,  3, 2, 5, 999.95, "delivered", "2024-06-01"),
        (5,  4, 1, 1,  49.99, "delivered", "2024-09-01"),
        (6,  5, 5, 1,  79.99, "delivered", "2024-10-10"),
        (7,  6, 3, 1,  89.99, "delivered", "2024-08-25"),
        (8,  7, 2, 3, 599.97, "delivered", "2024-05-15"),
        (9,  8, 4, 1,  29.99, "delivered", "2024-11-01"),
        (10, 1, 5, 1,  79.99, "returned",  "2024-11-20"),
    ]
    cur.executemany(
        """INSERT OR IGNORE INTO orders
           (id, customer_id, product_id, quantity, total, status, order_date)
           VALUES (?,?,?,?,?,?,?)""",
        orders
    )

    conn.commit()
    conn.close()
    print(f"✅ Database initialized at {DB_PATH}")


if __name__ == "__main__":
    init_db()
