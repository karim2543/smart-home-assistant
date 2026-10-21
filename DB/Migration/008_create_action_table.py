import sqlite3
import os

def migrate():
    os.makedirs("DB", exist_ok=True)

    conn = sqlite3.connect("DB/database.db")
    cursor = conn.cursor()

    cursor.execute("PRAGMA foreign_keys = ON;")

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS action (
        id INTEGER PRIMARY KEY AUTOINCREMENT,

        cam_id INTEGER NOT NULL,
        person_id INTEGER NOT NULL,
        device_id INTEGER NOT NULL,

        event TEXT NOT NULL CHECK(event IN ('appearance', 'disappearance')),
        action TEXT,

        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

        FOREIGN KEY (cam_id) REFERENCES camera(id) ON DELETE CASCADE,
        FOREIGN KEY (person_id) REFERENCES person(id) ON DELETE CASCADE,
        FOREIGN KEY (device_id) REFERENCES device(id) ON DELETE CASCADE
    );
    """)

    conn.commit()
    conn.close()

migrate()