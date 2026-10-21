import sqlite3
import os

DB_PATH = os.path.join("DB", "database.db")

def migrate():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS recorded_video (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        cam_id INTEGER NOT NULL,
        video_name TEXT DEFAULT 'inactive',
        event_type TEXT,
        Motion_record BOOLEAN ,
        started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        ended_at TIMESTAMP,
        FOREIGN KEY (cam_id) REFERENCES camera(id)
        
    );
    """)

    conn.commit()
    conn.close()
    print("recorded video table created successfully.")

migrate()
