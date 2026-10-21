import sqlite3

DB_PATH = "DB/database.db"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


class Action:
    def __init__(self, id, cam_id, person_id, device_id, event, action=None, created_at=None):
        self.id = id
        self.cam_id = cam_id
        self.person_id = person_id
        self.device_id = device_id
        self.event = event
        self.action = action
        self.created_at = created_at

    # -------- CREATE --------
    @staticmethod
    def create(cam_id, person_id, device_id, event, action=None):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO action (cam_id, person_id, device_id, event, action)
            VALUES (?, ?, ?, ?, ?)
        """, (cam_id, person_id, device_id, event, action))

        conn.commit()
        action_id = cursor.lastrowid
        conn.close()

        return action_id

    # -------- GET BY ID --------
    @staticmethod
    def get_by_id(action_id):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, cam_id, person_id, device_id, event, action, created_at
            FROM action
            WHERE id = ?
        """, (action_id,))

        row = cursor.fetchone()
        conn.close()

        return Action(*row) if row else None

    # -------- GET BY CAMERA --------
    @staticmethod
    def get_by_camera(cam_id):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, cam_id, person_id, device_id, event, action, created_at
            FROM action
            WHERE cam_id = ?
            ORDER BY created_at DESC
        """)

        rows = cursor.fetchall()
        conn.close()

        return [Action(*row) for row in rows]

    # -------- GET BY PERSON --------
    @staticmethod
    def get_by_person(person_id):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, cam_id, person_id, device_id, event, action, created_at
            FROM action
            WHERE person_id = ?
            ORDER BY created_at DESC
        """)

        rows = cursor.fetchall()
        conn.close()

        return [Action(*row) for row in rows]

    # -------- FETCH BY PERSON NAME + CAM ID --------
    @staticmethod
    def fetch_by_person_name_and_cam_id(person_name, cam_id):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT 
                a.id,
                a.cam_id,
                a.person_id,
                a.device_id,
                a.event,
                a.action,
                a.created_at
            FROM action a
            JOIN person p ON a.person_id = p.id
            WHERE p.name = ?
            AND a.cam_id = ?
            ORDER BY a.created_at DESC
        """, (person_name, cam_id))

        rows = cursor.fetchall()
        conn.close()

        return [Action(*row) for row in rows]

    # -------- GET ALL --------
    @staticmethod
    def all():
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, cam_id, person_id, device_id, event, action, created_at
            FROM action
            ORDER BY created_at DESC
        """)

        rows = cursor.fetchall()
        conn.close()

        return [Action(*row) for row in rows]

    # -------- DELETE --------
    @staticmethod
    def delete(action_id):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("DELETE FROM action WHERE id = ?", (action_id,))

        conn.commit()
        conn.close()

    def __repr__(self):
        return (
            f"<Action id={self.id} cam_id={self.cam_id} "
            f"person_id={self.person_id} device_id={self.device_id} "
            f"event={self.event} action={self.action} "
            f"created_at={self.created_at}>"
        )
    @staticmethod
    def update(action_id, cam_id, person_id, device_id, event, action):
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE action
            SET cam_id = ?,
                person_id = ?,
                device_id = ?,
                event = ?,
                action = ?
            WHERE id = ?
        """, (cam_id, person_id, device_id, event, action, action_id))

        conn.commit()
        conn.close()
    @staticmethod
    def upsert(action_id, cam_id, person_id, device_id, event, action):
        conn = get_connection()
        cursor = conn.cursor()

        if action_id is None:
            cursor.execute("""
                INSERT INTO action (cam_id, person_id, device_id, event, action)
                VALUES (?, ?, ?, ?, ?)
            """, (cam_id, person_id, device_id, event, action))

            conn.commit()
            new_id = cursor.lastrowid
            conn.close()
            return new_id

        else:
            cursor.execute("""
                UPDATE action
                SET cam_id = ?,
                    person_id = ?,
                    device_id = ?,
                    event = ?,
                    action = ?
                WHERE id = ?
            """, (cam_id, person_id, device_id, event, action, action_id))

            conn.commit()
            conn.close()
            return action_id