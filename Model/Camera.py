import sqlite3
import os

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DB_PATH = os.path.join(ROOT_DIR, "DB", "database.db")


class Camera:
    TABLE_NAME = "camera"

    def __init__(
        self,
        room_id,
        path="record",
        motion_record=0,
        access_level=0,
        status="inactive",
        designation=None,
        route=None,
        tcp_ip=None,
        tcp_port=None,
        record_duration=None,
        record_in_motion_duration=None,
        motion_threshold=None,
        motion_min_area=None,
        id=None,
        created_at=None
    ):
        self.id = id
        self.room_id = room_id
        self.status = status
        self.path = path
        self.route = route
        self.designation = designation
        self.motion_record = motion_record
        self.access_level = access_level
        self.created_at = created_at
        self.tcp_ip = tcp_ip
        self.tcp_port = tcp_port
        self.record_duration = record_duration
        self.record_in_motion_duration = record_in_motion_duration
        self.motion_threshold = motion_threshold
        self.motion_min_area = motion_min_area

    @staticmethod
    def _connect():
        conn = sqlite3.connect(DB_PATH, timeout=5.0)
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def save(self):
        """Insert new camera record."""
        conn = self._connect()
        cursor = conn.cursor()
        cursor.execute(f"""
            INSERT INTO {self.TABLE_NAME}
            (room_id, status, path, route, designation, Motion_record, access_level,
             tcp_ip, tcp_port, record_Duration, record_in_motion_duration, motion_threshold, motion_min_area)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            self.room_id, self.status, self.path, self.route, self.designation,
            self.motion_record, self.access_level, self.tcp_ip, self.tcp_port,
            self.record_duration, self.record_in_motion_duration, self.motion_threshold, self.motion_min_area
        ))
        conn.commit()
        conn.close()

    @classmethod
    def _from_row(cls, row):
        """Helper to instantiate from DB row"""
        return cls(
            id=row[0],
            room_id=row[1],
            status=row[2],
            path=row[3],
            route=row[4],
            designation=row[5],
            motion_record=row[6],
            access_level=row[7],
            created_at=row[8],
            tcp_ip=row[9],
            tcp_port=row[10],
            record_duration=row[11],
            record_in_motion_duration=row[12],
            motion_threshold=row[13],
            motion_min_area=row[14]
        )

    @classmethod
    def all(cls):
        conn = cls._connect()
        cursor = conn.cursor()
        cursor.execute(f"""
            SELECT id, room_id, status, path, route, designation,
                   Motion_record, access_level, created_at,
                   tcp_ip, tcp_port,
                   record_Duration, record_in_motion_duration,
                   motion_threshold, motion_min_area
            FROM {cls.TABLE_NAME}
        """)
        rows = cursor.fetchall()
        conn.close()
        return [cls._from_row(row) for row in rows]

    @classmethod
    def get(cls, cam_id):
        conn = cls._connect()
        cursor = conn.cursor()
        cursor.execute(f"""
            SELECT id, room_id, status, path, route, designation,
                   Motion_record, access_level, created_at,
                   tcp_ip, tcp_port,
                   record_Duration, record_in_motion_duration,
                   motion_threshold, motion_min_area
            FROM {cls.TABLE_NAME} WHERE id=?
        """, (cam_id,))
        row = cursor.fetchone()
        conn.close()
        return cls._from_row(row) if row else None

    @classmethod
    def get_by_room(cls, room_id):
        conn = cls._connect()
        cursor = conn.cursor()
        cursor.execute(f"""
            SELECT id, room_id, status, path, route, designation,
                   Motion_record, access_level, created_at,
                   tcp_ip, tcp_port,
                   record_Duration, record_in_motion_duration,
                   motion_threshold, motion_min_area
            FROM {cls.TABLE_NAME} WHERE room_id=?
        """, (room_id,))
        rows = cursor.fetchall()
        conn.close()
        return [cls._from_row(row) for row in rows]

    def update_status(self, new_status):
        conn = self._connect()
        cursor = conn.cursor()
        cursor.execute(f"UPDATE {self.TABLE_NAME} SET status=? WHERE id=?", (new_status, self.id))
        conn.commit()
        conn.close()
        self.status = new_status

    def update_route(self, new_route=None):
        if new_route is None:
            return
        conn = self._connect()
        cursor = conn.cursor()
        cursor.execute(f"UPDATE {self.TABLE_NAME} SET route=? WHERE id=?", (new_route, self.id))
        conn.commit()
        conn.close()
        self.route = new_route

    def delete(self):
        conn = self._connect()
        cursor = conn.cursor()
        cursor.execute(f"DELETE FROM {self.TABLE_NAME} WHERE id=?", (self.id,))
        conn.commit()
        conn.close()

    @classmethod
    def clear(cls):
        conn = cls._connect()
        cursor = conn.cursor()
        cursor.execute(f"DELETE FROM {cls.TABLE_NAME}")
        conn.commit()
        conn.close()
        print(f"[INFO] Cleared all records from {cls.TABLE_NAME}.")

    def __repr__(self):
        return (f"<Camera id={self.id} room_id={self.room_id} status={self.status} "
                f"path='{self.path}' route='{self.route}' "
                f"tcp={self.tcp_ip}:{self.tcp_port} "
                f"access_level={self.access_level} motion_record={self.motion_record} "
                f"record_duration={self.record_duration} motion_threshold={self.motion_threshold}>")
    def getRecordingDir(self):
        """Return the absolute directory where this camera stores recordings."""
        if not self.path:
            raise ValueError(f"Camera {self.id} has no path configured")
        abs_path = os.path.join(ROOT_DIR, self.path)
        os.makedirs(abs_path, exist_ok=True)
        return abs_path
    def getRecordedFilePath(self, filename):
        """Return absolute path of a specific video file for this camera."""
        return os.path.join(self.get_recording_dir(), filename)

        
    def update_access_level(self, level):
        conn = self._connect()
        cursor = conn.cursor()

        cursor.execute(f"""
            UPDATE {self.TABLE_NAME}
            SET access_level = ?
            WHERE id = ?
        """, (level, self.id))

        conn.commit()
        conn.close()

        self.access_level = level
    def save_or_update(self):
        conn = self._connect()
        cursor = conn.cursor()

        if self.id:  # 🔄 UPDATE
            cursor.execute(f"""
                UPDATE {self.TABLE_NAME}
                SET room_id=?,
                    status=?,
                    path=?,
                    route=?,
                    designation=?,
                    Motion_record=?,
                    access_level=?,
                    tcp_ip=?,
                    tcp_port=?,
                    record_Duration=?,
                    record_in_motion_duration=?,
                    motion_threshold=?,
                    motion_min_area=?
                WHERE id=?
            """, (
                self.room_id,
                self.status,
                self.path,
                self.route,
                self.designation,
                self.motion_record,
                self.access_level,
                self.tcp_ip,
                self.tcp_port,
                self.record_duration,
                self.record_in_motion_duration,
                self.motion_threshold,
                self.motion_min_area,
                self.id
            ))

        else:  # ➕ INSERT
            cursor.execute(f"""
                INSERT INTO {self.TABLE_NAME}
                (room_id, status, path, route, designation, Motion_record, access_level,
                tcp_ip, tcp_port, record_Duration, record_in_motion_duration, motion_threshold, motion_min_area)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                self.room_id,
                self.status,
                self.path,
                self.route,
                self.designation,
                self.motion_record,
                self.access_level,
                self.tcp_ip,
                self.tcp_port,
                self.record_duration,
                self.record_in_motion_duration,
                self.motion_threshold,
                self.motion_min_area
            ))

            self.id = cursor.lastrowid  # 👈 important

        conn.commit()
        conn.close()