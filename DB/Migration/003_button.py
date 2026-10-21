import sqlite3
import os

def migrate():
    os.makedirs("DB", exist_ok=True)

    conn = sqlite3.connect("DB/database.db")
    cursor = conn.cursor()

    cursor.execute("PRAGMA foreign_keys = ON;")

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS button (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        pin_name TEXT NOT NULL,
        room_id INTEGER NOT NULL,
        action_to_device INTEGER NOT NULL,
        action_type TEXT NOT NULL CHECK(action_type IN ('ON', 'OFF', 'TOGGLE')),
        
        FOREIGN KEY (room_id) REFERENCES rooms(id) ON DELETE CASCADE,
        FOREIGN KEY (action_to_device) REFERENCES device(id) ON DELETE CASCADE,

        UNIQUE(pin_name, room_id)
    );
    """)

    conn.commit()
    conn.close()
migrate()
