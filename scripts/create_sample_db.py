import sqlite3
import random
from datetime import date, timedelta
from pathlib import Path

db_path = Path("data/sample.db")
db_path.parent.mkdir(exist_ok=True)
if db_path.exists():
    db_path.unlink()

conn = sqlite3.connect(db_path)
cur = conn.cursor()

cur.executescript("""
CREATE TABLE customers (
    id INTEGER PRIMARY KEY,
    name TEXT,
    city TEXT
);
CREATE TABLE orders (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER,
    amount REAL,
    order_date TEXT,
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);
""")

first = ["Asha", "Ravi", "Priya", "Amit", "Sneha", "Karan", "Neha", "Rahul"]
last = ["Sharma", "Patil", "Mehta", "Iyer", "Khan", "Gupta", "Nair", "Joshi"]
cities = ["Mumbai", "Pune", "Delhi", "Bengaluru", "Chennai"]

customers = [
    (i, f"{random.choice(first)} {random.choice(last)}", random.choice(cities))
    for i in range(1, 51)
]
cur.executemany("INSERT INTO customers VALUES (?, ?, ?)", customers)

start = date(2025, 1, 1)
orders = [
    (
        i,
        random.randint(1, 50),
        round(random.uniform(100, 5000), 2),
        (start + timedelta(days=random.randint(0, (date.today() - start).days))).isoformat(),
    )
    for i in range(1, 301)
]
cur.executemany("INSERT INTO orders VALUES (?, ?, ?, ?)", orders)

conn.commit()
conn.close()
print("Database created at", db_path)