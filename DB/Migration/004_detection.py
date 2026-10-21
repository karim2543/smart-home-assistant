import sqlite3
import os

DB_PATH = os.path.join("DB", "database.db")

def migrate():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE detection_action (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    user_id INTEGER NOT NULL,
    camera_id INTEGER NOT NULL,
    device_id INTEGER NOT NULL,

    action_type TEXT NOT NULL,   -- ON / OFF / TOGGLE

    cooldown INTEGER DEFAULT 5,
    last_triggered DATETIME,

    is_active INTEGER DEFAULT 1,

    FOREIGN KEY(user_id) REFERENCES users(id),
    FOREIGN KEY(camera_id) REFERENCES camera(id),
    FOREIGN KEY(device_id) REFERENCES device(id)
);
    """)

    conn.commit()
    conn.close()
    print("Camera table created successfully (TCP kept, HTTP removed).")

migrate()
