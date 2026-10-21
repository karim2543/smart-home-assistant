import sqlite3
import os

def migrate():
    os.makedirs("DB", exist_ok=True)

    conn = sqlite3.connect("DB/database.db")
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS rooms (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE
    );
    """)

    conn.commit()
    conn.close()
migrate()
