import sqlite3
from pathlib import Path
DB_PATH = Path(__file__).parent / 'prices.db'

def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    return conn

def init_db():
    with get_db() as conn:
        conn.executescript('''
        CREATE TABLE IF NOT EXISTS sources (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, domain TEXT NOT NULL UNIQUE, title_selector TEXT NOT NULL, price_selector TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1);
        CREATE TABLE IF NOT EXISTS products (id INTEGER PRIMARY KEY AUTOINCREMENT, source_id INTEGER NOT NULL REFERENCES sources(id), title TEXT NOT NULL, url TEXT NOT NULL UNIQUE, target_price INTEGER CHECK (target_price > 0), active INTEGER NOT NULL DEFAULT 1);
        CREATE TABLE IF NOT EXISTS runs (id INTEGER PRIMARY KEY AUTOINCREMENT, started_at TEXT NOT NULL, result TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS observations (id INTEGER PRIMARY KEY AUTOINCREMENT, product_id INTEGER NOT NULL REFERENCES products(id), run_id INTEGER NOT NULL REFERENCES runs(id), observed_at TEXT NOT NULL, price INTEGER CHECK (price > 0), status TEXT NOT NULL, error TEXT);
        CREATE TABLE IF NOT EXISTS events (id TEXT PRIMARY KEY NOT NULL, product_id INTEGER NOT NULL REFERENCES products(id), observation_id INTEGER NOT NULL UNIQUE REFERENCES observations(id), old_price INTEGER, new_price INTEGER NOT NULL CHECK (new_price > 0), observed_at TEXT NOT NULL, reasons TEXT NOT NULL);
        ''')
    conn.close()

if __name__ == '__main__':
    init_db()
