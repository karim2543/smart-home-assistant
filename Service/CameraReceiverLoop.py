import threading
import socket
import struct
import cv2 # type: ignore
import numpy as np # type: ignore
import time
import os
import sys
from datetime import datetime
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
from Model.Camera import Camera
from Model.RecordedVideo import RecordedVideo
# ---------------- CAMERA LOOP CLASS ----------------
class CameraReceiverLoop:
    def __init__(self, cam_id):
        self.cam_id = cam_id
        self.record_id = None
        self.videoname = ""
        cam=Camera(cam_id)
        self.room_id=cam.room_id
        

        # Camera config will be loaded
        self.tcp_host = None
        self.tcp_port = None
        self.recording_path = None
        self.access_level = 0
        self.event_type = "motion"

        # Recording & Motion
        self.is_recording = False
        self.record_duration = 0
        self.record_in_motion_duration = 2
        self.current_record_frames = 0
        self.start_at = None
        self.end_at = None
        self.fps = 25
        self.last_frame = None
        self.is_in_motion = False
        self.motion_last_seen = None
        self.motion_threshold = 5000
        self.motion_min_area = 800
        self.motion_detector = cv2.createBackgroundSubtractorMOG2(
            history=500, varThreshold=16, detectShadows=True
        )

        # Internal
        self.latest_frame = None
        self.video_writer = None
        self.lock = threading.Lock()
        self.running = False
        self.tcp_sock = None
        self.frame_counter = 0
        self.current_timestamp = ""

        self.LoadCameraInfo(cam_id)

    # ---------------- TCP UTIL ----------------
    def recvall(self, sock, size):
        data = b""
        while len(data) < size:
            try:
                packet = sock.recv(size - len(data))
                if not packet:
                    return None
                data += packet
            except:
                return None
        return data

    # ---------------- MOTION ----------------
    def detect_motion(self, frame):
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        fgmask = self.motion_detector.apply(gray)
        _, thresh = cv2.threshold(fgmask, 244, 255, cv2.THRESH_BINARY)
        thresh = cv2.erode(thresh, None, iterations=2)
        thresh = cv2.dilate(thresh, None, iterations=2)
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        motion_pixels = 0
        for c in contours:
            if cv2.contourArea(c) < self.motion_min_area:
                continue
            motion_pixels += cv2.contourArea(c)

        if motion_pixels > self.motion_threshold:
            self.is_in_motion = True
            self.motion_last_seen = time.time()
            return True

        if self.motion_last_seen and time.time() - self.motion_last_seen > self.record_in_motion_duration:
            self.is_in_motion = False

        return False

    # ---------------- RECORDING ----------------
    def recording_file_path(self):
        return os.path.join(self.recording_path, f"{self.record_id}_{self.cam_id}.avi")

    def start_recording(self):
        if self.is_recording or self.latest_frame is None:
            return
        LAST_RECORD = RecordedVideo.createEmptyRecord(self.cam_id)
        self.record_id = LAST_RECORD.id
        self.videoname = f"{self.record_id}_{self.cam_id}.avi"
        h, w, _ = self.latest_frame.shape
        self.start_at = datetime.utcnow().isoformat()
        self.is_recording = True
        self.current_record_frames = 0

        fourcc = cv2.VideoWriter_fourcc(*"XVID")
        self.video_writer = cv2.VideoWriter(self.recording_file_path(), fourcc, self.fps, (w, h))
        print(f"[REC] Recording started: {self.videoname}")

    def stop_recording(self):
        if not self.is_recording:
            return
        self.is_recording = False
        self.end_at = datetime.utcnow().replace(microsecond=0).isoformat()
        if self.video_writer:
            self.video_writer.release()
            self.video_writer = None

        # Stretch video to fit actual duration
        self.StretchToFit(self.recording_file_path(), self.start_at, self.end_at)
        print(f"[REC] Recording stopped: {self.videoname}")
        self.saveRecord()

    def write_frame(self, frame):
        if self.video_writer:
            self.frame_counter += 1
            self.current_record_frames += 1
            self.last_frame = frame.copy()

            if self.frame_counter % 5 == 0:
                self.current_timestamp = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")

            if self.current_timestamp:
                font = cv2.FONT_HERSHEY_SIMPLEX
                font_scale = 0.35
                color = (0, 255, 255)
                thickness = 1
                text_x, text_y = 10, frame.shape[0] - 10
                cv2.putText(frame, self.current_timestamp, (text_x, text_y), font, font_scale, color, thickness, cv2.LINE_AA)

            self.video_writer.write(frame)

            if self.record_duration > 0:
                elapsed = (datetime.utcnow() - datetime.fromisoformat(self.start_at)).total_seconds()
                if elapsed >= self.record_duration:
                    self.stop_recording()
                    self.start_recording()

    def StretchToFit(self, video_path, start_at, end_at):
        cap = cv2.VideoCapture(video_path)
        frames = []
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            frames.append(frame)
        cap.release()

        if len(frames) == 0:
            return

        t_start = datetime.fromisoformat(start_at)
        t_end = datetime.fromisoformat(end_at)
        duration_seconds = (t_end - t_start).total_seconds()
        expected_frames = max(1, int(duration_seconds * self.fps))

        new_frames = []
        for i in range(expected_frames):
            idx = int(i * len(frames) / expected_frames)
            new_frames.append(frames[idx])

        h, w, _ = new_frames[0].shape
        fourcc = cv2.VideoWriter_fourcc(*"XVID")
        out = cv2.VideoWriter(video_path, fourcc, self.fps, (w, h))
        for frame in new_frames:
            out.write(frame)
        out.release()

    # ---------------- TCP LOOP ----------------
    def tcp_receiver_loop(self):
        while self.running:
            try:
                self.tcp_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                self.tcp_sock.connect((self.tcp_host, self.tcp_port))
                print(f"[TCP] Connected to {self.tcp_host}:{self.tcp_port}")

                while self.running:
                    raw_len = self.recvall(self.tcp_sock, 4)
                    if raw_len is None:
                        raise ConnectionError("Connection closed by server")
                    frame_len = struct.unpack(">I", raw_len)[0]
                    frame_data = self.recvall(self.tcp_sock, frame_len)
                    if frame_data is None:
                        continue

                    frame = cv2.imdecode(np.frombuffer(frame_data, dtype=np.uint8), cv2.IMREAD_COLOR)
                    if frame is None:
                        continue

                    motion = self.detect_motion(frame)
                    with self.lock:
                        self.latest_frame = frame

                    # Recording logic
                    if self.event_type == "motion":
                        if motion and not self.is_recording:
                            self.start_recording()
                        if self.is_recording:
                            if not self.is_in_motion and (time.time() - self.motion_last_seen > self.record_in_motion_duration):
                                self.stop_recording()
                                continue
                            self.write_frame(frame)
                    else:
                        if not self.is_recording:
                            self.start_recording()
                        self.write_frame(frame)

            except Exception as e:
                print(f"[TCP] Connection lost: {e}. Reconnecting in 3 seconds...")
                time.sleep(3)
                with self.lock:
                    black = np.zeros((480, 640, 3), dtype=np.uint8)
                    cv2.putText(black, "LIVE INACTIVE NOW", (50, 240),
                                cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2, cv2.LINE_AA)
                    self.latest_frame = black
                if self.is_recording:
                    self.stop_recording()
            finally:
                if self.tcp_sock:
                    self.tcp_sock.close()
                    self.tcp_sock = None

        print("[TCP] Receiver loop stopped")

    # ---------------- FLASK STREAM ----------------
    def generate_stream(self):
        while self.running:
            with self.lock:
                if self.latest_frame is None:
                    frame = np.zeros((480, 640, 3), dtype=np.uint8)
                    cv2.putText(frame, "LIVE INACTIVE NOW", (50, 240),
                                cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2, cv2.LINE_AA)
                else:
                    frame = self.latest_frame.copy()

            _, jpeg = cv2.imencode(".jpg", frame)
            frame_bytes = jpeg.tobytes()
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
            time.sleep(1 / self.fps)

    # ---------------- START / STOP ----------------
    def start(self):
        self.running = True
        self.tcp_thread = threading.Thread(target=self.tcp_receiver_loop, daemon=True)
        self.tcp_thread.start()

    def stop(self):
        self.running = False
        if self.tcp_sock:
            self.tcp_sock.close()
        if hasattr(self, 'tcp_thread'):
            self.tcp_thread.join()
        print(f"[SYSTEM] Camera {self.cam_id} stopped.")

    # ---------------- DB INTEGRATION ----------------
    def LoadCameraInfo(self, CAM_ID):
        CAMERA = Camera.get(CAM_ID)
        self.record_id = None
        self.videoname = ""
        self.tcp_host = CAMERA.tcp_ip
        self.tcp_port = CAMERA.tcp_port
        self.recording_path = CAMERA.path
        self.access_level = CAMERA.access_level
        self.event_type = "motion" if CAMERA.motion_record else "Normal"
        os.makedirs(self.recording_path, exist_ok=True)
        self.motion_threshold = CAMERA.motion_threshold
        self.motion_min_area = CAMERA.motion_min_area
        self.record_duration = CAMERA.record_duration
        self.record_in_motion_duration = CAMERA.record_in_motion_duration

    def saveRecord(self):
        self.end_at = datetime.utcnow().isoformat()
        if self.record_id:
            obj = RecordedVideo.get(self.record_id)
            obj.video_name = self.videoname
            obj.event_type = self.event_type
            obj.motion_record = self.is_in_motion
            obj.ended_at = self.end_at
            obj.save()
    # ---------------- FETCH SINGLE FRAME ----------------
    def fetchRecentFrame(self, copy=True):
        """
        Return the most recent frame received from the camera.
        If no frame is available, returns None.
        Thread-safe access using lock.
        """
        with self.lock:
            if self.latest_frame is None:
                return None
            if copy:
                return self.latest_frame.copy()
            else:
                return self.latest_frame

#################################################################
#1. Recevoir un flux vidéo TCP
    #Elle se connecte à une caméra via socket TCP
    #Elle reçoit des images JPEG encodées
    #Elle reconstruit les frames OpenCV
#2. Détecter du mouvement
    #Utilise OpenCV background subtraction (MOG2)
    #Détecte activité dans la scène
#3. Enregistrer automatiquement des vidéos
    #Démarre un enregistrement si mouvement détecté
    #Stoppe après absence de mouvement
    #Sauvegarde en .avi
#4. Corriger la durée de la vidéo
    #“StretchToFit” ajuste la vidéo selon la durée réelle
#5. Fournir un stream Flask
    #Génère un flux MJPEG pour affichage web
#################################################################