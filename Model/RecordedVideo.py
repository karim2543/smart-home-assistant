import sqlite3
import os
import datetime
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DB_PATH = os.path.join(ROOT_DIR, "DB", "database.db")


class RecordedVideo:
    TABLE_NAME = "recorded_video"

    def __init__(self, cam_id, video_name, event_type, motion_record, started_at=None, ended_at=None, id=None):
        self.id = id
        self.cam_id = cam_id
        self.video_name = video_name
        self.event_type = event_type
        self.motion_record = motion_record
        self.started_at = started_at
        self.ended_at = ended_at

    @staticmethod
    def _connect():
        conn = sqlite3.connect(DB_PATH, timeout=5.0)
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def save(self):
        conn = self._connect()
        cursor = conn.cursor()

        # Normalize timestamps before saving
        started_at = self._normalize_timestamp(self.started_at)
        ended_at = self._normalize_timestamp(self.ended_at)

        if self.id:  # Update existing record
            cursor.execute(f"""
                UPDATE {self.TABLE_NAME}
                SET cam_id=?, video_name=?, event_type=?, Motion_record=?, started_at=?, ended_at=?
                WHERE id=?
            """, (self.cam_id, self.video_name, self.event_type, self.motion_record,
                  started_at, ended_at, self.id))
        else:  # Insert new record
            cursor.execute(f"""
                INSERT INTO {self.TABLE_NAME} (cam_id, video_name, event_type, Motion_record, started_at, ended_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (self.cam_id, self.video_name, self.event_type, self.motion_record,
                  started_at, ended_at))
            self.id = cursor.lastrowid

        conn.commit()
        conn.close()

        # update instance fields after normalization
        self.started_at, self.ended_at = started_at, ended_at

    @classmethod
    def all(cls):
        conn = cls._connect()
        cursor = conn.cursor()
        cursor.execute(f"""
            SELECT id, cam_id, video_name, event_type, Motion_record, started_at, ended_at
            FROM {cls.TABLE_NAME}
        """)
        rows = cursor.fetchall()
        conn.close()
        return [cls(*row[1:], id=row[0]) for row in rows]

    @classmethod
    def get_by_camera(cls, cam_id):
        conn = cls._connect()
        cursor = conn.cursor()
        cursor.execute(f"""
            SELECT id, cam_id, video_name, event_type, Motion_record, started_at, ended_at
            FROM {cls.TABLE_NAME} WHERE cam_id=?
        """, (cam_id,))
        rows = cursor.fetchall()
        conn.close()
        return [cls(*row[1:], id=row[0]) for row in rows]

    @classmethod
    def get(cls, video_id):
        conn = cls._connect()
        cursor = conn.cursor()
        cursor.execute(f"""
            SELECT id, cam_id, video_name, event_type, Motion_record, started_at, ended_at
            FROM {cls.TABLE_NAME} WHERE id=?
        """, (video_id,))
        row = cursor.fetchone()
        conn.close()
        if row:
            return cls(*row[1:], id=row[0])
        return None

    def update_end_time(self, new_end_time):
        new_end_time = self._normalize_timestamp(new_end_time)
        conn = self._connect()
        cursor = conn.cursor()
        cursor.execute(f"""
            UPDATE {self.TABLE_NAME} SET ended_at=? WHERE id=?
        """, (new_end_time, self.id))
        conn.commit()
        conn.close()
        self.ended_at = new_end_time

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
        return (f"<RecordedVideo id={self.id} cam_id={self.cam_id} "
                f"video_name='{self.video_name}' event_type='{self.event_type}' "
                f"motion_record={self.motion_record} started_at='{self.started_at}' ended_at='{self.ended_at}'>")
    
    @classmethod
    def createEmptyRecord(cls, cam_id):
        conn = cls._connect()
        cursor = conn.cursor()

        # Insert the record with only cam_id
        cursor.execute(f"""
            INSERT INTO {cls.TABLE_NAME} (cam_id)
            VALUES (?)
        """, (cam_id,))
        conn.commit()

        # Safely fetch the inserted row using last_insert_rowid()
        cursor.execute(f"""
            SELECT id, cam_id, video_name, event_type, Motion_record, started_at, ended_at
            FROM {cls.TABLE_NAME}
            WHERE id = ?
        """, (cursor.lastrowid,))

        row = cursor.fetchone()
        conn.close()

        return cls(
            id=row[0],
            cam_id=row[1],
            video_name=row[2],
            event_type=row[3],
            motion_record=row[4],
            started_at=row[5],
            ended_at=row[6]
        )
    @classmethod
    def getByCameraAndDate(cls, cam_id, date):
        """
        Return all *completed* records of a camera on the given date, sorted by start time.
        Only records that have both started_at and ended_at are returned.
        """
        conn = cls._connect()
        cursor = conn.cursor()
        cursor.execute(f"""
            SELECT id, cam_id, video_name, event_type, Motion_record, started_at, ended_at
            FROM {cls.TABLE_NAME}
            WHERE cam_id = ?
            AND date(started_at) = ?
            AND started_at IS NOT NULL
            AND ended_at IS NOT NULL
            ORDER BY started_at ASC
        """, (cam_id, date))
        rows = cursor.fetchall()
        conn.close()
        return [cls(*row[1:], id=row[0]) for row in rows]
    @staticmethod
    def mergeContinuesSegments(records, threshold=1.0):
        """Merge consecutive recordings with ≤ threshold seconds gap."""
        if not records:
            return []

        from datetime import datetime
        merged = []
        current_start = datetime.fromisoformat(records[0].started_at)
        current_end = datetime.fromisoformat(records[0].ended_at)

        for r in records[1:]:
            start = datetime.fromisoformat(r.started_at)
            end = datetime.fromisoformat(r.ended_at)
            gap = (start - current_end).total_seconds()
            if gap <= threshold:
                # extend current segment
                current_end = max(current_end, end)
            else:
                merged.append({"start": current_start, "end": current_end, "type": "recorded"})
                merged.append({"start": current_end, "end": start, "type": "gap"})
                current_start, current_end = start, end

        merged.append({"start": current_start, "end": current_end, "type": "recorded"})
        return merged
    @classmethod
    def getTimeline(cls, cam_id, date, threshold=1.0):
        records = cls.getByCameraAndDate(cam_id, date)
        return cls.mergeContinuesSegments(records, threshold)
    


    @staticmethod
    def fillDayGaps(records, date):
        """
        Given a list of segments (from getTimeline), fill missing parts of the day with 'gap' segments.
        Each segment in `records` must contain 'start', 'end', and 'type' keys.
        """
        from datetime import datetime, timedelta

        full_day = []
        day_start = datetime.combine(date, datetime.min.time())
        day_end = day_start + timedelta(days=1)

        # Sort records by start time
        records = sorted(records, key=lambda r: r["start"])

        current = day_start
        for seg in records:
            # Fill a gap before this recording
            if seg["start"] > current:
                full_day.append({
                    "type": "gap",
                    "start": current,
                    "end": seg["start"]
                })
            full_day.append(seg)
            current = seg["end"]

        # Fill final gap until midnight
        if current < day_end:
            full_day.append({
                "type": "gap",
                "start": current,
                "end": day_end
            })

        return full_day


    def findSegmentForTime(timeline, timestamp):
        """
        Return the segment in `timeline` that covers the given timestamp.
        Inclusive of microseconds, ignores tiny rounding errors.
        """
        # floor timestamp microseconds for comparison
        ts = timestamp.replace(microsecond=0)
        for seg in timeline:
            start = seg["start"].replace(microsecond=0)
            end = seg["end"].replace(microsecond=0)
            if start <= ts <= end:  # make end inclusive
                return seg
        return None

   

    @staticmethod
    def _normalize_timestamp(ts):
        """Normalize timestamp to 'YYYY-MM-DD HH:MM:SS' string (SQLite safe)."""
        if ts is None:
            return None
        if isinstance(ts, datetime.datetime):
            return ts.strftime("%Y-%m-%d %H:%M:%S")
        ts = str(ts).replace("T", " ").split(".")[0].strip()
        return ts


























    @classmethod
    def getRecordAt(cls, cam_id, timestamp):
        """
        Return the recording of a camera that contains the timestamp.
        Only returns a record if timestamp is within started_at and ended_at (ended_at can be NULL for ongoing recording).
        `timestamp` can be a datetime object or ISO string.
        """
        import datetime as dt  # module-safe

        # Ensure timestamp is a datetime object
        if isinstance(timestamp, str):
            try:
                timestamp = dt.datetime.strptime(timestamp, "%Y-%m-%d %H:%M:%S")
            except ValueError:
                try:
                    timestamp = dt.datetime.fromisoformat(timestamp)
                except ValueError:
                    raise ValueError(f"Invalid timestamp format: {timestamp}")
        elif not isinstance(timestamp, dt.datetime):
            raise ValueError("timestamp must be a datetime object or ISO string")

        conn = cls._connect()
        cursor = conn.cursor()

        cursor.execute(f"""
            SELECT id, cam_id, video_name, event_type, Motion_record, started_at, ended_at
            FROM {cls.TABLE_NAME}
            WHERE cam_id = ?
            AND started_at <= ?
            AND ended_at >= ?
            AND ended_at IS NOT NULL
            LIMIT 1
        """, (cam_id, timestamp.strftime("%Y-%m-%d %H:%M:%S"), timestamp.strftime("%Y-%m-%d %H:%M:%S")))

        row = cursor.fetchone()
        conn.close()

        if row:
            started_at, ended_at = row[5], row[6]

            # Convert to datetime safely
            if isinstance(started_at, str):
                started_at = dt.datetime.strptime(started_at, "%Y-%m-%d %H:%M:%S")
            if isinstance(ended_at, str) and ended_at is not None:
                ended_at = dt.datetime.strptime(ended_at, "%Y-%m-%d %H:%M:%S")

            return cls(
            cam_id=row[1],
            video_name=row[2],
            event_type=row[3],
            motion_record=row[4],  # lowercase
            started_at=started_at,
            ended_at=ended_at,
            id=row[0]
        )

        return None
