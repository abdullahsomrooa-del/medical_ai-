import sqlite3
from datetime import date, timedelta

DB_NAME = "pharmacy.db"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    
    # 1. Medicines Table
    c.execute('''
        CREATE TABLE IF NOT EXISTS medicines (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            batch_no TEXT UNIQUE NOT NULL,
            category TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            expiry_date TEXT NOT NULL
        )
    ''')
    
    # 2. Sales History Table
    c.execute('''
        CREATE TABLE IF NOT EXISTS sales (
            sale_id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_name TEXT,
            medicine_name TEXT,
            quantity INTEGER,
            total_price REAL,
            sale_date TEXT
        )
    ''')
    
    # Agar database khali hai to sample data add karein
    c.execute("SELECT COUNT(*) FROM medicines")
    if c.fetchone()[0] == 0:
        today = date.today()
        sample_meds = [
            ("Panadol 500mg", "B-101", "Analgesic", 120, 35.0, str(today + timedelta(days=240))),
            ("Augmentin 625mg", "B-102", "Antibiotic", 45, 450.0, str(today + timedelta(days=40))),  # Expiring Soon
            ("Brufen 400mg", "B-103", "Painkiller", 7, 60.0, str(today + timedelta(days=190))),    # Low Stock
            ("Risek 20mg", "B-104", "Gastro", 50, 320.0, str(today - timedelta(days=15))),         # Expired
            ("Flagyl 400mg", "B-105", "Antibiotic", 85, 45.0, str(today + timedelta(days=150))),
            ("Calpol Syrup", "B-106", "Pediatric", 30, 110.0, str(today + timedelta(days=25))),    # Expiring Soon
            ("Arinac Forte", "B-107", "Cold & Flu", 6, 95.0, str(today + timedelta(days=300))),    # Low Stock
            ("Surbex Z", "B-108", "Multivitamin", 60, 580.0, str(today + timedelta(days=365))),
            ("Disprin 300mg", "B-109", "Analgesic", 200, 15.0, str(today + timedelta(days=110))),
            ("Softin 10mg", "B-110", "Anti-Allergy", 40, 180.0, str(today - timedelta(days=5)))    # Expired
        ]
        c.executemany('''
            INSERT INTO medicines (name, batch_no, category, quantity, unit_price, expiry_date)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', sample_meds)
        
    conn.commit()
    conn.close()

def get_all_medicines():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM medicines")
    rows = [dict(row) for row in c.fetchall()]
    conn.close()
    return rows

def add_medicine(name, batch_no, category, qty, price, expiry):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    try:
        c.execute('''
            INSERT INTO medicines (name, batch_no, category, quantity, unit_price, expiry_date)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (name, batch_no, category, qty, price, str(expiry)))
        conn.commit()
        return True, "Medicine added successfully!"
    except sqlite3.IntegrityError:
        return False, "Error: Batch Number already exists!"
    finally:
        conn.close()

def delete_medicine(med_id):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("DELETE FROM medicines WHERE id = ?", (med_id,))
    conn.commit()
    conn.close()

def record_sale(customer_name, cart_items, sale_date):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    for item in cart_items:
        # Stock deduct karein
        c.execute("UPDATE medicines SET quantity = quantity - ? WHERE id = ?", (item["qty"], item["id"]))
        # Sales history mein save karein
        c.execute('''
            INSERT INTO sales (customer_name, medicine_name, quantity, total_price, sale_date)
            VALUES (?, ?, ?, ?, ?)
        ''', (customer_name, item["name"], item["qty"], item["total"], sale_date))
    conn.commit()
    conn.close()

def get_sales_history():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM sales ORDER BY sale_id DESC")
    rows = [dict(row) for row in c.fetchall()]
    conn.close()
    return rows
