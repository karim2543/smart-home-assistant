import sqlite3
import os

DB_PATH = os.path.join("DB", "database.db")

def migrate():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS camera (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        room_id INTEGER NOT NULL,
        status TEXT DEFAULT 'inactive',
        path TEXT NOT NULL,
        route TEXT,
        designation TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        Motion_record INTEGER NOT NULL DEFAULT 0,
        access_level INTEGER NOT NULL DEFAULT 0,
        tcp_port INTEGER,
        tcp_ip TEXT,
        record_duration INTEGER DEFAULT 0,
        record_in_motion_duration INTEGER DEFAULT 2,
        motion_threshold INTEGER DEFAULT 5000,
        motion_min_area INTEGER DEFAULT 800,
        FOREIGN KEY (room_id) REFERENCES room(id)
    );
    """)

    conn.commit()
    conn.close()
    print("Camera table created successfully (TCP kept, HTTP removed).")

migrate()
