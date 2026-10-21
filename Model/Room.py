import sqlite3

DB_PATH = "DB/database.db"

def get_connection():
    return sqlite3.connect(DB_PATH)

class Room:
    def __init__(self, id, name):
        self.id = id
        self.name = name

    # -------- CREATE --------
    @staticmethod
    def create(name):
        conn = get_connection()
        cursor = conn.cursor()

        try:
            cursor.execute(
                "INSERT INTO rooms (name) VALUES (?)",
                (name,)
            )
            conn.commit()
            return cursor.lastrowid
        except sqlite3.IntegrityError:
            return None  # room already exists
        finally:
            conn.close()

    # -------- GET BY ID --------
    @staticmethod
    def get_by_id(room_id):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT id, name FROM rooms WHERE id = ?",
            (room_id,)
        )

        row = cursor.fetchone()
        conn.close()

        if row:
            return Room(*row)
        return None

    # -------- GET BY NAME --------
    @staticmethod
    def get_by_name(name):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT id, name FROM rooms WHERE name = ?",
            (name,)
        )

        row = cursor.fetchone()
        conn.close()

        if row:
            return Room(*row)
        return None

    # -------- LIST ALL --------
    @staticmethod
    def all():
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT id, name FROM rooms")
        rows = cursor.fetchall()
        conn.close()

        return [Room(*row) for row in rows]

    # -------- DELETE --------
    @staticmethod
    def delete(room_id):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("DELETE FROM rooms WHERE id = ?", (room_id,))
        conn.commit()
        conn.close()
    @classmethod
    def getName(cls, room_id):
        """
        Return the name of the room given its ID.
        Returns None if not found.
        """
        room = cls.get_by_id(room_id)
        return room.name if room else None
    @staticmethod
    def update(room_id, name):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "UPDATE rooms SET name = ? WHERE id = ?",
            (name, room_id)
        )

        conn.commit()
        conn.close()