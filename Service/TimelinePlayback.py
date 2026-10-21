import cv2 # type: ignore
import os
import numpy as np # type: ignore
import sys
import time  # for sleep
from datetime import datetime, timedelta, date, time as datetime_time  # rename to avoid conflict

# ensure Model package is in path
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

from Model.Camera import Camera
from Model.RecordedVideo import RecordedVideo


class TimelinePlayback:
    def __init__(self, cam_id, date, start_time=None, speed=1.0):
        self.cam_id = cam_id
        self.date = date
        self.speed = speed
        self.paused = False
        self.stopped = False

        camera = Camera.get(cam_id)
        self.folder = camera.path + "/"

        # timeline with datetime objects, with gaps filled
        self.timeline = self._prepare_timeline()

        self.recorded_video = None
        self.file_path = None
        self.video_ended = True
        self.is_gap = True

        # OpenCV capture object and last frame index
        self.cap = None
        self.last_frame_index = -1

        # playback cursor
        self.cursor = datetime.combine(self.date, start_time) if start_time else datetime.combine(self.date, datetime.min.time())
        print(f"[DEBUG] Initialized TimelinePlayback: cursor={self.cursor}, cam_id={self.cam_id}")

    def checkIfTimeOutOfRange(self):
        if not self.recorded_video:
            return True
        return not (self.recorded_video.started_at <= self.cursor <= self.recorded_video.ended_at)

    def loadNextRecordedVideo(self):
        record = RecordedVideo.getRecordAt(self.cam_id, self.cursor)
        if record:
            # Convert started_at and ended_at to datetime if they are strings
            if isinstance(record.started_at, str):
                record.started_at = datetime.fromisoformat(record.started_at)
            if isinstance(record.ended_at, str):
                record.ended_at = datetime.fromisoformat(record.ended_at)

            self.recorded_video = record
            self.file_path = os.path.join(self.folder, record.video_name)
            self.video_ended = False
            self.is_gap = False
            # release old capture if any
            if self.cap:
                self.cap.release()
            self.cap = cv2.VideoCapture(self.file_path)
            if not self.cap.isOpened():
                print("[DEBUG] Failed to open video")
                self.cap = None
            self.last_frame_index = -1
        else:
            self.recorded_video = None
            self.file_path = None
            self.video_ended = True
            self.is_gap = True
            if self.cap:
                self.cap.release()
                self.cap = None

    def checkIfIsGap(self):
        """
        Checks if the current cursor is in a gap.
        Uses microsecond-safe segment lookup.
        """
        segment = RecordedVideo.findSegmentForTime(self.timeline, self.cursor)
        if not segment or segment["type"] == "gap":
            self.is_gap = True
            # Debug output on cursor and timeline segment
            
            return True

        self.is_gap = False
        # Debug output to verify cursor inside a recording
       
        return False
    def _prepare_timeline(self):
        records = RecordedVideo.getTimeline(self.cam_id, self.date)
        for r in records:
            if isinstance(r["start"], str):
                r["start"] = datetime.fromisoformat(r["start"])
            if isinstance(r["end"], str):
                r["end"] = datetime.fromisoformat(r["end"])
        return RecordedVideo.fillDayGaps(records, self.date)

    def pause(self):
        self.paused = True

    def resume(self):
        self.paused = False

    def stop(self):
        self.stopped = True
        if self.cap:
            self.cap.release()
            self.cap = None

    def set_speed(self, speed):
        self.speed = speed

    def _get_frame_for_time(self, timestamp):
        # Check if current timestamp falls in a gap
        if self.checkIfIsGap():
            return self._dark_frame(f"NO RECORD (Gap) {timestamp.strftime('%H:%M:%S')}")

        # Check if current recorded video is valid
        if not self.recorded_video or self.checkIfTimeOutOfRange():
            self.loadNextRecordedVideo()
            # If loading fails, show debug info on black frame
            if not self.recorded_video or not self.cap:
                info = "NO RECORD"
                if not self.recorded_video:
                    info += " (No record found)"
                elif not self.cap:
                    info += f" ({self.file_path})"
                return self._dark_frame(f"{info}\n{timestamp.strftime('%H:%M:%S')}", width=640, height=360)

        # Otherwise, read frame from video
        return self._read_frame_from_video(timestamp, self.recorded_video.started_at)

    def _dark_frame(self, message="NO RECORD", width=640, height=360):
        frame = np.zeros((height, width, 3), dtype=np.uint8)
        cv2.putText(frame, message, (50, height // 2),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
        return frame

    def _read_frame_from_video(self, timestamp, segment_start):
        if not self.cap:
            return self._dark_frame()

        fps = self.cap.get(cv2.CAP_PROP_FPS) or 25
        frame_index = int((timestamp - segment_start).total_seconds() * fps)

        # seek only if necessary
        if frame_index < self.last_frame_index:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
        else:
            # fast-forward if sequential
            for _ in range(self.last_frame_index + 1, frame_index):
                ret, _ = self.cap.read()
                if not ret:
                    return self._dark_frame()

        ret, frame = self.cap.read()
        if ret:
            self.last_frame_index = frame_index
            return frame
        return self._dark_frame()

    def generator(self):
        while not self.stopped:
            if self.paused:
                time.sleep(0.05)
                continue

            frame = self._get_frame_for_time(self.cursor)
            yield frame

            if self.cap and self.cap.isOpened():
                fps = self.cap.get(cv2.CAP_PROP_FPS) or 25
            else:
                fps = 25

            # advance cursor according to fps and speed
            self.cursor += timedelta(seconds=1 / fps * self.speed)
            time.sleep(max(0.001, 1.0 / (fps * self.speed)))
    def set_date(self, new_date, start_time=None):
            """
            Change the playback date.
            Resets timeline, cursor, and loaded video.
            
            :param new_date: datetime.date object
            :param start_time: optional datetime.time object for starting cursor
            """
            if not isinstance(new_date, date):
                raise ValueError("new_date must be a datetime.date object")

            self.date = new_date
            # Reset cursor to start of day or provided start_time
            self.cursor = datetime.combine(self.date, start_time) if start_time else datetime.combine(self.date, datetime.min.time())
           
            # Rebuild timeline for new date
            self.timeline = self._prepare_timeline()
            # Clear loaded video and release capture
            self.recorded_video = None
            self.file_path = None
            self.video_ended = True
            self.is_gap = True
            if self.cap:
                self.cap.release()
                self.cap = None
            self.last_frame_index = -1
#C’est un lecteur vidéo intelligent basé sur le temps + historique caméra.