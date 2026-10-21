import sqlite3

DB_PATH = "DB/database.db"

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


class Button:
    def __init__(self, id, pin_name, room_id, action_to_device, action_type, name=None):
        self.id = id
        self.pin_name = pin_name
        self.room_id = room_id
        self.action_to_device = action_to_device
        self.action_type = action_type
        self.name = name or pin_name  # fallback = pin_name

    # -------- CREATE --------
    @staticmethod
    def create(pin_name, room_id, action_to_device, action_type, name=None):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO button (pin_name, room_id, action_to_device, action_type, name)
            VALUES (?, ?, ?, ?, ?)
        """, (pin_name, room_id, action_to_device, action_type, name))

        conn.commit()
        button_id = cursor.lastrowid
        conn.close()
        return button_id

    # -------- GET BY ID --------
    @staticmethod
    def get_by_id(button_id):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, pin_name, room_id, action_to_device, action_type, name
            FROM button
            WHERE id = ?
        """, (button_id,))

        row = cursor.fetchone()
        conn.close()

        return Button(*row) if row else None

    # -------- GET BY PIN + ROOM --------
    @staticmethod
    def get_by_pin_and_room(pin_name, room_id):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, pin_name, room_id, action_to_device, action_type, name
            FROM button
            WHERE pin_name = ? AND room_id = ?
        """, (pin_name, room_id))

        row = cursor.fetchone()
        conn.close()

        return Button(*row) if row else None

    # -------- LIST BY ROOM --------
    @staticmethod
    def get_by_room(room_id):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, pin_name, room_id, action_to_device, action_type, name
            FROM button
            WHERE room_id = ?
        """, (room_id,))

        rows = cursor.fetchall()
        conn.close()

        return [Button(*row) for row in rows]

    # -------- LIST ALL --------
    @staticmethod
    def all():
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, pin_name, room_id, action_to_device, action_type, name
            FROM button
        """)

        rows = cursor.fetchall()
        conn.close()

        return [Button(*row) for row in rows]

    # -------- UPDATE MAPPING --------
    @staticmethod
    def update(button_id, action_to_device, action_type):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE button
            SET action_to_device = ?, action_type = ?
            WHERE id = ?
        """, (action_to_device, action_type, button_id))

        conn.commit()
        conn.close()

    # -------- UPDATE NAME --------
    @staticmethod
    def update_name(button_id, name):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE button
            SET name = ?
            WHERE id = ?
        """, (name, button_id))

        conn.commit()
        conn.close()
    @staticmethod
    def get_by_pin(pin_name):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, pin_name, room_id, action_to_device, action_type, name
            FROM button
            WHERE pin_name = ?
        """, (pin_name,))

        row = cursor.fetchone()
        conn.close()

        return Button(*row) if row else None