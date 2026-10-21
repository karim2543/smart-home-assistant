import sqlite3

DB_PATH = "DB/database.db"

def get_connection():
    return sqlite3.connect(DB_PATH)

class User:
    def __init__(self, id, name, password_hash, created_at):
        self.id = id
        self.name = name
        self.password_hash = password_hash
        self.created_at = created_at

    # -------- CREATE --------
    @staticmethod
    def create(name, password_hash):
        conn = get_connection()
        cursor = conn.cursor()

        try:
            cursor.execute(
                "INSERT INTO users (name, password_hash) VALUES (?, ?)",
                (name, password_hash)
            )
            conn.commit()
            return cursor.lastrowid
        except sqlite3.IntegrityError:
            return None  # user already exists
        finally:
            conn.close()

    # -------- GET BY NAME --------
    @staticmethod
    def get_by_name(name):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT id, name, password_hash, created_at FROM users WHERE name = ?",
            (name,)
        )

        row = cursor.fetchone()
        conn.close()

        if row:
            return User(*row)
        return None

    # -------- GET BY ID --------
    @staticmethod
    def get_by_id(user_id):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT id, name, password_hash, created_at FROM users WHERE id = ?",
            (user_id,)
        )

        row = cursor.fetchone()
        conn.close()

        if row:
            return User(*row)
        return None

    # -------- DELETE --------
    @staticmethod
    def delete(user_id):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("DELETE FROM users WHERE id = ?", (user_id,))
        conn.commit()
        conn.close()

    # -------- LIST ALL --------
    @staticmethod
    def all():
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT id, name, password_hash, created_at FROM users")
        rows = cursor.fetchall()
        conn.close()

        return [User(*row) for row in rows]