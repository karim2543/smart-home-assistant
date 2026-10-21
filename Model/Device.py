import sqlite3

DB_PATH = "DB/database.db"

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

class Device:
    def __init__(self, id, pin_name, last_state, name, room_id):
        self.id = id
        self.pin_name = pin_name
        self.last_state = last_state
        self.name = name
        self.room_id = room_id

    # -------- CREATE --------
    @staticmethod
    def create(pin_name, name, room_id, last_state=0):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO device (pin_name, last_state, name, room_id)
            VALUES (?, ?, ?, ?)
            """,
            (pin_name, last_state, name, room_id)
        )

        conn.commit()
        device_id = cursor.lastrowid
        conn.close()
        return device_id

    # -------- GET BY ID --------
    @staticmethod
    def get_by_id(device_id):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT id, pin_name, last_state, name, room_id FROM device WHERE id = ?",
            (device_id,)
        )

        row = cursor.fetchone()
        conn.close()

        return Device(*row) if row else None

    # -------- GET BY PIN --------
    @staticmethod
    def get_by_pin(pin_name):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT id, pin_name, last_state, name, room_id FROM device WHERE pin_name = ?",
            (pin_name,)
        )

        row = cursor.fetchone()
        conn.close()

        return Device(*row) if row else None

    # -------- GET BY ROOM --------
    @staticmethod
    def get_by_room(room_id):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT id, pin_name, last_state, name, room_id FROM device WHERE room_id = ?",
            (room_id,)
        )

        rows = cursor.fetchall()
        conn.close()

        return [Device(*row) for row in rows]

    # -------- UPDATE STATE --------
    @staticmethod
    def update_state(device_id, state):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "UPDATE device SET last_state = ? WHERE id = ?",
            (state, device_id)
        )

        conn.commit()
        conn.close()

    # -------- DELETE --------
    @staticmethod
    def delete(device_id):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("DELETE FROM device WHERE id = ?", (device_id,))
        conn.commit()
        conn.close()

    # -------- LIST ALL --------
    @staticmethod
    def all():
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT id, pin_name, last_state, name, room_id FROM device")
        rows = cursor.fetchall()
        conn.close()

        return [Device(*row) for row in rows]