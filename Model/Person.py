import sqlite3

DB_PATH = "DB/database.db"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


class Person:
    def __init__(self, id, name, created_at=None):
        self.id = id
        self.name = name
        self.created_at = created_at

    # -------- CREATE --------
    @staticmethod
    def create(name):
        conn = get_connection()
        cursor = conn.cursor()

        try:
            cursor.execute("""
                INSERT INTO person (name)
                VALUES (?)
            """, (name,))
            conn.commit()
            person_id = cursor.lastrowid
        except sqlite3.IntegrityError:
            # name already exists (UNIQUE constraint)
            cursor.execute("SELECT id FROM person WHERE name = ?", (name,))
            row = cursor.fetchone()
            person_id = row[0] if row else None

        conn.close()
        return person_id

    # -------- GET BY ID --------
    @staticmethod
    def get_by_id(person_id):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, name, created_at
            FROM person
            WHERE id = ?
        """, (person_id,))

        row = cursor.fetchone()
        conn.close()

        return Person(*row) if row else None

    # -------- GET BY NAME --------
    @staticmethod
    def get_by_name(name):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, name, created_at
            FROM person
            WHERE name = ?
        """, (name,))

        row = cursor.fetchone()
        conn.close()

        return Person(*row) if row else None

    # -------- LIST ALL --------
    @staticmethod
    def all():
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, name, created_at
            FROM person
        """)

        rows = cursor.fetchall()
        conn.close()

        return [Person(*row) for row in rows]

    # -------- UPDATE NAME --------
    @staticmethod
    def update_name(person_id, new_name):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE person
            SET name = ?
            WHERE id = ?
        """, (new_name, person_id))

        conn.commit()
        conn.close()

    # -------- DELETE --------
    @staticmethod
    def delete(person_id):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            DELETE FROM person
            WHERE id = ?
        """, (person_id,))

        conn.commit()
        conn.close()

    def __repr__(self):
        return f"<Person id={self.id} name='{self.name}' created_at={self.created_at}>"
    



    @staticmethod
    def get_id_by_name(name):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id FROM person WHERE name = ?
        """, (name,))

        row = cursor.fetchone()
        conn.close()

        return row[0] if row else None