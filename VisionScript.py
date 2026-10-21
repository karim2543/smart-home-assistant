import cv2  # type: ignore
import numpy as np  # type: ignore
import threading
import time
import requests # type: ignore
import os
import json

from Detection.Toolbox.ImgBox import ImgBox
from Detection.FaceDetectionRetail.FaceDetectionRetail import FaceDetectionRetail
from Recognition.FaceReIDRetail.FaceReidentificationRetail import FaceReidentificationRetail
from Detection.PersonDetectionMobileNet.PersonDetectionMobileNet import PersonDetectionMobileNet
from Recognition.PersonReidentificationRetail.PersonReidentificationRetail import PersonReidentificationRetail


# =====================================================
# ROUTES
# =====================================================
SERVER_URL = "http://127.0.0.1:5000"
CAMERA_BASE = f"{SERVER_URL}/camera"


# =====================================================
# ONE GLOBAL LOCK FOR ANY OPENVINO ACCESS
# =====================================================
ov_lock = threading.Lock()


# =====================================================
# CAMERA LOADER
# =====================================================
def load_cameras(manager):
    try:
        r = requests.get(f"{CAMERA_BASE}/ai/camera_status", timeout=2)
        data = r.json()

        for cam_id, info in data.items():
            cam_id_int = int(cam_id)

            # Build the correct stream route if the server does not provide one
            url = info.get("url") or f"{CAMERA_BASE}/stream/{cam_id_int}"

            if cam_id_int not in manager.pipelines:
                print(f"[AUTO] Adding camera {cam_id_int} -> {url}")
                manager.add_camera(cam_id_int, url)

    except Exception as e:
        print("[ERROR] cannot load cameras:", e)


# =====================================================
# UTILS
# =====================================================
def center(box):
    return ((box.xmin + box.xmax) / 2, (box.ymin + box.ymax) / 2)


def cosine(a, b):
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-6))


def iou(a, b):
    x1 = max(a.xmin, b.xmin)
    y1 = max(a.ymin, b.ymin)
    x2 = min(a.xmax, b.xmax)
    y2 = min(a.ymax, b.ymax)

    inter = max(0, x2 - x1) * max(0, y2 - y1)
    if inter <= 0:
        return 0.0

    area_a = (a.xmax - a.xmin) * (a.ymax - a.ymin)
    area_b = (b.xmax - b.xmin) * (b.ymax - b.ymin)

    return inter / (area_a + area_b - inter + 1e-6)


# =====================================================
# FACE DB
# =====================================================
class FaceDB:
    def __init__(self, threshold=0.55, path="face_db.json"):
        self.data = {}
        self.threshold = threshold
        self.path = path
        self.load()

    def match(self, emb):
        best_name, best_score = None, -1

        for name, emb_list in self.data.items():
            for stored in emb_list:
                score = cosine(emb, stored)
                if score > best_score:
                    best_score = score
                    best_name = name

        if best_score < self.threshold:
            return None, best_score

        return best_name, best_score

    def add(self, name, emb):
        if name not in self.data:
            self.data[name] = []
        self.data[name].append(emb)

    def save(self):
        serializable = {
            name: [e.tolist() for e in emb_list]
            for name, emb_list in self.data.items()
        }
        with open(self.path, "w") as f:
            json.dump(serializable, f)

        print("[DB] Saved JSON")

    def load(self):
        if not os.path.exists(self.path):
            return

        with open(self.path, "r") as f:
            raw = json.load(f)

        for name, emb_list in raw.items():
            self.data[name] = [np.array(e) for e in emb_list]

        print("[DB] Loaded JSON:", list(self.data.keys()))


# =====================================================
# TRACK
# =====================================================
class Track:
    def __init__(self, tid):
        self.id = tid
        self.person_box = None
        self.face_box = None
        self.name = f"Person_{tid}"
        self.name_history = []
        self.last_seen_time = time.time()
        self.face_embedding = None
        self.disappeared_sent = False


# =====================================================
# GLOBAL MODELS
# =====================================================
class GlobalModels:
    def __init__(self):
        self.face_det = FaceDetectionRetail(conf_threshold=0.5)
        self.face_reid = FaceReidentificationRetail()
        self.person_det = PersonDetectionMobileNet(conf_threshold=0.6)
        self.person_reid = PersonReidentificationRetail()


# =====================================================
# PIPELINE: CAPTURE ONLY
# =====================================================
class FusionPipeline:
    def __init__(self, cam_id, url, models, server_url=SERVER_URL):
        self.cam_id = cam_id
        self.url = url
        self.server_url = server_url

        self.face_det = models.face_det
        self.face_reid = models.face_reid
        self.person_det = models.person_det
        self.person_reid = models.person_reid

        self.db = FaceDB()
        self.tracks = {}
        self.next_id = 0

        self.lock = threading.Lock()
        self.out_lock = threading.Lock()
        self.frame = None
        self.output_frame = None

        self.running = True
        self.active = True

        self.mode = "standby"
        self.enroll_name = None

        self.enroll_db = {}
        self.unknowns = []

        self.report_cache = {}
        self.report_cooldown = 10.0
        self.enroll_target = 50

    def grab(self):
        stream = requests.get(self.url, stream=True)
        buf = b""

        for chunk in stream.iter_content(1024):
            if not self.running:
                break

            buf += chunk
            a = buf.find(b"\xff\xd8")
            b = buf.find(b"\xff\xd9")

            if a != -1 and b != -1:
                jpg = buf[a:b + 2]
                buf = buf[b + 2:]

                frame = cv2.imdecode(np.frombuffer(jpg, np.uint8), 1)
                if frame is not None:
                    with self.lock:
                        self.frame = frame

        try:
            stream.close()
        except:
            pass

    def report(self, payload):
        print("[REPORT CALLED]", payload)   # 👈 ADD THIS

        try:
            payload["camera_id"] = self.cam_id
            requests.post(
                f"{self.server_url}/camera/ai/report",
                json=payload,
                timeout=0.3
            )
        except Exception as e:
            print("[REPORT ERROR]", e)

    def set_output(self, frame):
        with self.out_lock:
            self.output_frame = frame

    def get_output(self):
        with self.out_lock:
            if self.output_frame is None:
                return None
            return self.output_frame.copy()

    def track_persons(self, persons):
        new_tracks = {}

        for p in persons:
            best_id = None
            best_score = 0.3

            for tid, t in self.tracks.items():
                if t.person_box is None:
                    continue

                score = iou(p, t.person_box)
                if score > best_score:
                    best_score = score
                    best_id = tid

            if best_id is None:
                best_id = self.next_id
                self.next_id += 1

            t = new_tracks.get(best_id, self.tracks.get(best_id, Track(best_id)))
            t.person_box = p
            t.last_seen_time = time.time()
            t.disappeared_sent = False
            new_tracks[best_id] = t

        self.tracks = new_tracks

    def handle_unknown(self, emb):
        now = time.time()

        best_cluster = None
        best_score = 0.0

        for cluster in self.unknowns:
            if len(cluster["embeddings"]) == 0:
                continue

            centroid = np.mean(cluster["embeddings"], axis=0)
            sim = cosine(emb, centroid)

            if sim > best_score:
                best_score = sim
                best_cluster = cluster

        if best_cluster is None or best_score < 0.3:
            new_cluster = {
                "id": len(self.unknowns),
                "embeddings": [emb],
                "last_seen": now,
                "name": f"Unknown_{len(self.unknowns)}"
            }
            self.unknowns.append(new_cluster)
            return new_cluster["name"]

        best_cluster["last_seen"] = now
        if len(best_cluster["embeddings"]) < 20:
            best_cluster["embeddings"].append(emb)
        return best_cluster["name"]

    def check_disappear(self):
        now = time.time()

        for t in list(self.tracks.values()):
            if now - t.last_seen_time > 20:
                if not t.disappeared_sent:
                    t.disappeared_sent = True
                    self.report({
                        "type": "disappear",
                        "name": t.name
                    })

    def apply_faces(self, faces, embeddings):
        self.cleanup_unknowns()

        for f, emb in zip(faces, embeddings):
            if emb is None:
                continue

            best_track = None
            best_score = 0.3

            for t in self.tracks.values():
                if t.person_box is None:
                    continue

                cx, cy = center(f)

                if (
                    t.person_box.xmin <= cx <= t.person_box.xmax and
                    t.person_box.ymin <= cy <= t.person_box.ymax
                ):
                    score = iou(f, t.person_box)
                    if score > best_score:
                        best_score = score
                        best_track = t

            if best_track is None:
                best_track = Track(self.next_id)
                self.tracks[self.next_id] = best_track
                self.next_id += 1

            if self.mode == "enrollment" and self.enroll_name:
                name = self.enroll_name

                if name not in self.enroll_db:
                    self.enroll_db[name] = []

                bucket = self.enroll_db[name]

                if len(bucket) < self.enroll_target:
                    ok = True
                    for e in bucket:
                        if cosine(e, emb) >= 0.6:
                            ok = False
                            break

                    if ok:
                        bucket.append(emb)

                        try:
                            requests.post(
                                f"{self.server_url}/camera/ai/enroll_progress",
                                json={
                                    "camera_id": self.cam_id,
                                    "name": name,
                                    "count": len(bucket)
                                },
                                timeout=0.3
                            )
                        except:
                            pass

                if len(bucket) >= self.enroll_target:
                    for e in bucket:
                        self.db.add(name, e)

                    self.db.save()

                    try:
                        requests.post(
                            f"{self.server_url}/camera/ai/enroll_complete",
                            json={
                                "camera_id": self.cam_id,
                                "name": name
                            },
                            timeout=0.3
                        )
                    except:
                        pass

                    print(f"[ENROLL DONE] {name} saved to DB")
                    self.mode = "detection"
                    self.enroll_name = None
                    self.enroll_db[name] = []

                detected_name = name

            else:
                detected_name, _ = self.db.match(emb)
                if detected_name is None:
                    detected_name = self.handle_unknown(emb)

            best_track.name_history.append(detected_name)
            best_track.name_history = best_track.name_history[-10:]

            best_track.name = max(
                set(best_track.name_history),
                key=best_track.name_history.count
            )

            best_track.face_box = f
            best_track.face_embedding = emb

            if self.mode == "detection":
                now = time.time()
                key = f"{self.cam_id}:{best_track.name}"
                last = self.report_cache.get(key, 0)

                if now - last > self.report_cooldown:
                    self.report({
                        "type": "detection",
                        "name": best_track.name
                    })
                    self.report_cache[key] = now

    def cleanup_unknowns(self):
        now = time.time()
        self.unknowns = [u for u in self.unknowns if now - u["last_seen"] < 60]

    def process_frame(self, frame):
        # ---------------- DETECTION (locked inference) ----------------
        with ov_lock:
            persons = self.person_det.predict_boxes(frame)
            faces = self.face_det.predict_boxes(frame)

        # ---------------- TRACKING ----------------
        self.track_persons(persons)

        # ---------------- FACE EMBEDDINGS ----------------
        with ov_lock:
            embeddings = [self.face_reid.extract_embedding(f) for f in faces]

        # ---------------- CORE LOGIC (enroll / recognition) ----------------
        self.apply_faces(faces, embeddings)

        # ---------------- DISAPPEAR HANDLING ----------------
        self.check_disappear()

        # ---------------- DRAW OVERLAYS ----------------
        for t in self.tracks.values():
            if t.person_box:
                t.person_box.draw_on_frame(frame, (255, 0, 0))
            if t.face_box:
                t.face_box.draw_on_frame(frame, (0, 255, 0))

        # ---------------- SEND FRAME FOR UI PREVIEW (FIX) ----------------
        try:
            _, buffer = cv2.imencode(".jpg", frame)

            requests.post(
                f"{self.server_url}/camera/ai/frame_with_box",
                files={
                    "image": buffer.tobytes()
                },
                data={
                    "camera_id": str(self.cam_id)
                },
                timeout=0.3
            )
        except Exception as e:
            # never block pipeline if UI fails
            pass
    def process_frame(self, frame):
        # ---------------- DETECTION (locked inference) ----------------
        with ov_lock:
            persons = self.person_det.predict_boxes(frame)
            faces = self.face_det.predict_boxes(frame)

        # ---------------- TRACKING ----------------
        self.track_persons(persons)

        # ---------------- FACE EMBEDDINGS ----------------
        with ov_lock:
            embeddings = [self.face_reid.extract_embedding(f) for f in faces]

        # ---------------- CORE LOGIC (enroll / recognition) ----------------
        self.apply_faces(faces, embeddings)

        # ---------------- DISAPPEAR HANDLING ----------------
        self.check_disappear()

        # ---------------- DRAW OVERLAYS ----------------
        for t in self.tracks.values():
            if t.person_box:
                t.person_box.draw_on_frame(frame, (255, 0, 0))
            if t.face_box:
                t.face_box.draw_on_frame(frame, (0, 255, 0))

        # ---------------- SEND FRAME FOR UI PREVIEW (FIX) ----------------
        try:
            _, buffer = cv2.imencode(".jpg", frame)

            requests.post(
                f"{self.server_url}/camera/ai/frame_with_box",
                files={
                    "image": buffer.tobytes()
                },
                data={
                    "camera_id": str(self.cam_id)
                },
                timeout=0.3
            )
        except Exception as e:
            # never block pipeline if UI fails
            pass

        # ---------------- OUTPUT ----------------
        return frame
        # ---------------- OUTPUT ----------------
        return frame
    def run(self):
        threading.Thread(target=self.grab, daemon=True).start()

        while self.running:
            if not self.active:
                time.sleep(0.05)
                continue

            # No GUI here anymore
            time.sleep(0.01)


# =====================================================
# AI ENGINE: SINGLE INFERENCE WORKER
# =====================================================
class AIEngine:
    def __init__(self, manager):
        self.manager = manager
        self.cam_ids = []
        self.index = 0
        self.running = True

        threading.Thread(target=self.loop, daemon=True).start()

    def loop(self):
        while self.running:
            if not self.manager.pipelines:
                time.sleep(0.1)
                continue

            self.cam_ids = list(self.manager.pipelines.keys())
            if not self.cam_ids:
                time.sleep(0.1)
                continue

            if self.index >= len(self.cam_ids):
                self.index = 0

            cam_id = self.cam_ids[self.index]
            self.index = (self.index + 1) % len(self.cam_ids)

            pipeline = self.manager.pipelines.get(cam_id)
            if pipeline is None:
                continue

            with pipeline.lock:
                frame = pipeline.frame
                pipeline.frame = None

            if frame is None:
                continue

            try:
                out = pipeline.process_frame(frame)
                pipeline.set_output(out)
            except Exception as e:
                print(f"[AI ERROR] Camera {cam_id}:", e)

            time.sleep(0.03)


# =====================================================
# MANAGER
# =====================================================
class CameraPipelineManager:
    def __init__(self, models, server_url=SERVER_URL):
        self.models = models
        self.server_url = server_url
        self.pipelines = {}

        self.engine = AIEngine(self)

        threading.Thread(target=self.poll_loop, daemon=True).start()
        threading.Thread(target=load_cameras, args=(self,), daemon=True).start()

    def add_camera(self, cam_id, url):
        if cam_id not in self.pipelines:
            p = FusionPipeline(cam_id, url, self.models, self.server_url)
            self.pipelines[cam_id] = p
            threading.Thread(target=p.run, daemon=True).start()

    def poll_loop(self):
        while True:
            try:
                r = requests.get(f"{self.server_url}/camera/ai/camera_status", timeout=2)
                if r.status_code == 200:
                    data = r.json()

                    for cam_id, status in data.items():
                        cam_id = int(cam_id)

                        if cam_id in self.pipelines:
                            p = self.pipelines[cam_id]
                            new_mode = status.get("mode", "standby")

                            p.mode = new_mode
                            p.enroll_name = status.get("enroll_name")

                            if new_mode == "enrollment":
                                if p.enroll_name and p.enroll_name not in p.enroll_db:
                                    p.enroll_db[p.enroll_name] = []

                            if new_mode == "detection":
                                p.enroll_name = None

            except:
                pass

            time.sleep(3)


# =====================================================
# MAIN
# =====================================================
if __name__ == "__main__":
    models = GlobalModels()
    manager = CameraPipelineManager(models)

    print("[SYSTEM] AI Client started")

    while True:
        time.sleep(5)