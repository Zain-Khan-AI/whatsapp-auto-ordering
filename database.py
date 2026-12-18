import sqlite3
import uuid
from datetime import datetime

DB_NAME = "orders.db"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            order_id TEXT PRIMARY KEY,
            session_id TEXT,
            customer_name TEXT,
            customer_phone TEXT,
            items_ordered TEXT,
            special_notes TEXT,
            total_bill_pkr INTEGER,
            delivery_location TEXT,
            status TEXT,
            created_at TEXT,
            timestamp_iso TEXT
        )
    """)
    conn.commit()
    conn.close()

def create_order(session_id: str, name: str, phone: str, items_str: str, notes: str, total: int, location: str) -> str:
    order_id = f"BRH-{str(uuid.uuid4())[:4].upper()}"
    now = datetime.now()
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("""
        INSERT INTO orders (order_id, session_id, customer_name, customer_phone, items_ordered, special_notes, total_bill_pkr, delivery_location, status, created_at, timestamp_iso)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        order_id, session_id, name, phone, items_str,
        notes or "None", total, location, "Confirmed 🔥",
        now.strftime("%I:%M %p"), now.isoformat()
    ))
    conn.commit()
    conn.close()
    return order_id

def get_all_orders():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM orders ORDER BY rowid DESC")
    rows = [dict(r) for r in c.fetchall()]
    conn.close()
    return rows

def get_latest_user_order(session_id: str):
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM orders WHERE session_id = ? ORDER BY rowid DESC LIMIT 1", (session_id,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None

def update_order_location(order_id: str, new_location: str) -> bool:
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("UPDATE orders SET delivery_location = ? WHERE order_id = ?", (f"{new_location} (Updated 📍)", order_id))
    updated = c.rowcount > 0
    conn.commit()
    conn.close()
    return updated

def update_order_status(order_id: str, new_status: str) -> bool:
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("UPDATE orders SET status = ? WHERE order_id = ?", (new_status, order_id))
    updated = c.rowcount > 0
    conn.commit()
    conn.close()
    return updated
