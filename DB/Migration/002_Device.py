import sqlite3
import os

def migrate():
    os.makedirs("DB", exist_ok=True)

    conn = sqlite3.connect("DB/database.db")
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS device (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        pin_name TEXT NOT NULL UNIQUE,
        last_state INTEGER NOT NULL DEFAULT 0,
        name TEXT NOT NULL,
        room_id INTEGER NOT NULL,
        FOREIGN KEY (room_id) REFERENCES rooms(id) ON DELETE CASCADE
    );
    """)

    conn.commit()
    conn.close()

migrate()
