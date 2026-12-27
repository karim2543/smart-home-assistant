import time
import serial # type: ignore
import threading
import serial.tools.list_ports # type: ignore
from smartobject import SmartHomeManager
from flask import Blueprint, render_template, request, jsonify,Flask,send_from_directory ,Response ,session,redirect ,url_for # type: ignore
import warnings
warnings.filterwarnings("ignore",message=".*torch.jit.script.*deprecated.*",category=FutureWarning,module="torch.jit")
from TTS.api import TTS # type: ignore
import simpleaudio as sa  # type: ignore # to play wav
from werkzeug.security import check_password_hash # type: ignore
from Model.User import User
from flask_socketio import SocketIO # type: ignore
from Model.Button import Button, get_connection
from Model.Device import Device
from Model.Room import Room
import os 
from pathlib import Path
from dotenv import load_dotenv
import whisper # type: ignore
import uuid
import json
import sys
import cv2  # type: ignore
import base64
import subprocess
from collections import deque
from datetime import datetime, date, time
import time as time_module
from Model.Camera import Camera
from Service.CameraReceiverLoop import CameraReceiverLoop
from Service.TimelinePlayback import TimelinePlayback
from Model.RecordedVideo import RecordedVideo
from Model.Person import Person
from Model.Action import Action
from werkzeug.security import generate_password_hash # type: ignore
from functools import wraps
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return wrapper

load_dotenv(Path(__file__).resolve().parent / ".env", override=False)

app = Flask(__name__)
secret_key = os.getenv("FLASK_SECRET_KEY")
if not secret_key:
    raise RuntimeError("FLASK_SECRET_KEY environment variable is required")
app.secret_key = secret_key
socketio = SocketIO(app, cors_allowed_origins="*")

SERIAL_PORT = None
ser = None
ser_lock = threading.Lock()
running = True
VOICE_FOLDER = os.path.join(os.path.dirname(__file__), "voice")
os.makedirs(VOICE_FOLDER, exist_ok=True)
whisper_model = whisper.load_model("base")  # small + fast
FACE_DB_PATH = "face_db.json"

def load_face_db():
    if not os.path.exists(FACE_DB_PATH):
        return {}
    with open(FACE_DB_PATH, "r") as f:
        return json.load(f)

def save_face_db(data):
    with open(FACE_DB_PATH, "w") as f:
        json.dump(data, f, indent=4)

@app.route("/api/room/save", methods=["POST"])
@login_required
def save_room():
    data = request.get_json()
    room_id = data.get("id")
    name = data.get("name")
    if not name:
        return {"status": "error", "message": "Name required"}
    # UPDATE
    if room_id:
        Room.update(room_id, name)
        return {"status": "ok"}
    # CREATE
    new_id = Room.create(name)
    if not new_id:
        return {"status": "error", "message": "Room exists"}
    return {"status": "ok", "id": new_id}

@app.route("/api/room/<int:id>/delete", methods=["POST"])
@login_required
def delete_room(id):
    Room.delete(id)
    return {"status": "ok"}

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        user = User.get_by_name(username)
        if not user:
            return render_template("login.html", error="User not found")
        if not check_password_hash(user.password_hash, password):
            return render_template("login.html", error="Wrong password")
        # save session
        session["user_id"] = user.id
        session["username"] = user.name
        return redirect("/dashboard")  # change if needed
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

@app.route("/users")
@login_required
def users_page():
    return render_template("User.html", users=User.all())

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        hashed = generate_password_hash(password)
        user_id = User.create(username, hashed)
        if not user_id:
            return render_template("register.html", error="User already exists")
        return redirect("/login")
    return render_template("register.html")

@staticmethod
def delete_with_face(person_id):
    # 1. get person name
    person = Person.get_by_id(person_id)
    if not person:
        return

    name = person.name

    # 2. delete from DB
    Person.delete(person_id)

    # 3. remove from face_db.json
    db = load_face_db()

    if name in db:
        del db[name]
        save_face_db(db)

@app.route("/api/person/<int:id>/delete", methods=["POST"])
@login_required
def delete_person(id):
    Person.delete_with_face(id)
    return {"status": "ok"}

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

@app.route("/persons")
@login_required
def persons_page():
    return render_template("Persons.html", persons=Person.all())

@app.route("/api/user/save", methods=["POST"])
@login_required
def save_user():
    data = request.json

    user_id = data.get("id")
    name = data.get("name")
    password = data.get("password")

    if not name:
        return jsonify({"status": "error", "message": "Username required"})

    if user_id:
        user = User.get_by_id(user_id)
        if not user:
            return jsonify({"status": "error", "message": "User not found"})

        conn = get_connection()
        cursor = conn.cursor()

        if password:
            hashed = generate_password_hash(password)
            cursor.execute(
                "UPDATE users SET name=?, password_hash=? WHERE id=?",
                (name, hashed, user_id)
            )
        else:
            cursor.execute(
                "UPDATE users SET name=? WHERE id=?",
                (name, user_id)
            )

        conn.commit()
        conn.close()

    else:
        if not password:
            return jsonify({"status": "error", "message": "Password required"})

        hashed = generate_password_hash(password)
        new_id = User.create(name, hashed)

        if not new_id:
            return jsonify({"status": "error", "message": "User exists"})

    return jsonify({"status": "ok"})

@app.route("/api/user/<int:user_id>/delete", methods=["POST"])
@login_required
def delete_user(user_id):
    User.delete(user_id)
    return jsonify({"status": "ok"})

TTS_FOLDER = os.path.join(os.path.dirname(__file__), "tts")
os.makedirs(TTS_FOLDER, exist_ok=True)

# Use stable VITS model for clean audio
tts_model_name = "tts_models/en/vctk/vits"
tts = TTS(tts_model_name)

def generate_tts(text: str) -> str:
    """Generate TTS audio and return filename"""
    filename = f"{uuid.uuid4()}.wav"
    filepath = os.path.join(TTS_FOLDER, filename)
    tts.tts_to_file(text=text, file_path=filepath,speaker="p225")
    return filename

# =========================
# PROTOCOL FIX
# =========================
def state_to_cmd(state):
    return "U" if int(state) == 1 else "D"

# =========================
# ARDUINO DETECTION
# =========================
def find_arduino():
    global SERIAL_PORT

    ports = serial.tools.list_ports.comports()
    print("Scanning ports...")

    for p in ports:
        print("Trying:", p.device)

        try:
            s = serial.Serial(p.device, 9600, timeout=2)
            time_module.sleep(2)

            s.reset_input_buffer()

            s.write(b"ID-H\n")
            time_module.sleep(0.5)

            resp = s.readline().decode(errors="ignore").strip()
            print("Response:", resp)

            if resp.startswith("ID:"):
                print("✅ Arduino found:", p.device)

                SERIAL_PORT = p.device
                return s   # 🔥 SAVE PORT GLOBALLY
                

            s.close()

        except Exception as e:
            print("Port error:", p.device, e)

    print("❌ Auto-detect failed")
    return None


def connect_serial():
    global ser, SERIAL_PORT

    ser = find_arduino()

    if ser:
        print(f"✅ Connected via auto-detect: {SERIAL_PORT}")
        return

    # fallback ONLY if you REALLY want it
    if SERIAL_PORT:
        try:
            print(f"Trying last known port: {SERIAL_PORT}")
            ser = serial.Serial(SERIAL_PORT, 9600, timeout=1)
            time_module.sleep(2)
            print("✅ Connected via saved port")
            return

        except Exception as e:
            print("❌ Saved port failed:", e)

    print("❌ No Arduino connection")
    ser = None
            
# =========================
# SERIAL WRITE
# =========================
def send_to_arduino(msg):
    global ser

    if not ser:
        print("⚠️ Serial not connected or closed")
        return

    try:
        with ser_lock:
            ser.write((msg + "\n").encode())
            ser.flush()
            print("TX:", msg)

    except Exception as e:
        print("❌ Serial write error:", e)

        try:
            ser.close()
        except:
            pass

        ser = None

manager = SmartHomeManager(send_to_arduino)
manager.load_devices_from_db()
manager.build()

# =========================
# SERIAL LISTENER
# =========================
def serial_loop():
    global ser

    while running:
        if not ser:
            time_module.sleep(2)
            continue

        try:
            line = ser.readline().decode(errors="ignore").strip()

            if not line:
                continue

            print("RX:", line)

            # Expected: D5:1-R or A0:0-B
            if ":" in line and "-" in line:
                try:
                    pin, rest = line.split(":")
                    state, typ = rest.split("-")
                except ValueError:
                    print("⚠️ Bad format:", line)
                    continue

                # ===== UPDATE DEVICE STATE (CRITICAL) =====
                device = Device.get_by_pin(pin)
                if device:
                    new_state = int(state)

                    if device.last_state != new_state:
                        print(f"Updating {pin} -> {new_state}")

                        Device.update_state(device.id, new_state)

                        socketio.emit("device_update", {
                            "device_id": device.id,
                            "state": new_state
                        })

                else:
                    print(f"⚠️ No device mapped to pin {pin}")

                # ===== BUTTON EVENT =====
                if typ == "B":
                    handle_button(pin)

        except Exception as e:
            print("❌ Serial read error:", e)
            time_module.sleep(1)


# =========================
# BUTTON LOGIC
def handle_button(pin):
    print("Button pressed:", pin)

    # 1. resolve button ONLY by pin
    btn = Button.get_by_pin(pin)
    if not btn:
        print("No button found for pin")
        return

    # 2. resolve device from DB mapping
    device = Device.get_by_id(btn.action_to_device)
    if not device:
        print("No device linked")
        return

    # 3. compute state
    if btn.action_type == "TOGGLE":
        new_state = 0 if device.last_state else 1
    elif btn.action_type == "ON":
        new_state = 1
    elif btn.action_type == "OFF":
        new_state = 0
    else:
        print("Unknown action")
        return

    # 4. update DB
    Device.update_state(device.id, new_state)

    # 5. send to Arduino using DB pin_name (IMPORTANT)
    cmd = state_to_cmd(new_state)
    send_to_arduino(f"{device.pin_name}-{cmd}")

    # 6. notify frontend
    socketio.emit("device_update", {
        "device_id": device.id,
        "state": new_state
    })

# =========================
# ROUTES
# =========================

@app.route("/dashboard")
@login_required
def index():
    return render_template(
        "index.html",
        rooms=Room.all(),
        devices=Device.all(),
        buttons=Button.all()
    )

@app.route("/")
def home():
    return render_template("home.html")

@app.route("/login")
def loginPage():
    return render_template("login.html")  # or redirect if needed
# ---------- ROOMS ----------
@app.route("/rooms")
@login_required
def rooms_page():
    return render_template("rooms.html", rooms=Room.all())

@app.route("/room/<int:room_id>")
@login_required
def room_detail_page(room_id):
    room = Room.get_by_id(room_id)
    devices = Device.get_by_room(room_id)
    buttons = Button.get_by_room(room_id)

    buttons_with_devices = []
    for b in buttons:
        device = Device.get_by_id(b.action_to_device)
        buttons_with_devices.append({
            "button": b,
            "device": device
        })

    return render_template(
        "room_detail.html",
        room=room,
        devices=devices,
        buttons_with_devices=buttons_with_devices
    )

# ---------- DEVICES ----------
@app.route("/devices")
@login_required
def devices_page():
    return render_template("devices.html", devices=Device.all())

@app.route("/api/device/<int:id>/toggle", methods=["POST"])
def toggle_device(id):
    print("Toggle device:", id)

    device = Device.get_by_id(id)
    if not device:
        return {"error": "Device not found"}, 404

    new_state = 0 if device.last_state else 1
    Device.update_state(id, new_state)

    cmd = state_to_cmd(new_state)
    send_to_arduino(f"{device.pin_name}-{cmd}")

    socketio.emit("device_update", {
        "device_id": id,
        "state": new_state
    })

    return {"success": True, "state": new_state}

@app.route("/api/device/<int:id>/set/<int:state>", methods=["POST"])
def set_device(id, state):
    device = Device.get_by_id(id)
    if not device:
        return {"error": "Device not found"}, 404

    Device.update_state(id, state)

    cmd = state_to_cmd(state)
    send_to_arduino(f"{device.pin_name}-{cmd}")

    socketio.emit("device_update", {
        "device_id": id,
        "state": state
    })

    return {"success": True}

# ---------- BUTTONS ----------
@app.route("/buttons")
@login_required
def buttons_page():
    return render_template(
        "buttons.html",
        buttons=Button.all(),
        devices=Device.all(),   # 🔥 REQUIRED
        Device=Device
    )

@app.route("/api/button/<int:id>/map", methods=["POST"])
def map_button(id):
    data = request.json

    btn = Button.get_by_id(id)
    if not btn:
        return {"error": "Button not found"}, 404

    device_id = data.get("device_id")
    action_type = data.get("action_type")

    # normalize types (VERY IMPORTANT)
    device_id = int(device_id) if device_id else None

    Button.update(id, device_id, action_type)

    print(f"Mapped button {btn.pin_name} -> {device_id} ({action_type})")

    return {"success": True}
    
@app.route("/tts/<filename>")
def serve_tts(filename):
    return send_from_directory(TTS_FOLDER, filename)


@app.route("/devices_data")
def devices_data():
    devices = Device.all()
    return jsonify([{"id": d.id} for d in devices])


@app.route("/buttons_data")
def buttons_data():
    buttons = Button.all()
    return jsonify([{"id": b.id} for b in buttons])

@app.route("/api/button/<int:id>/rename", methods=["POST"])
def rename_button(id):
    data = request.json
    new_name = data.get("pin_name")

    if not new_name:
        return {"error": "Missing name"}, 400

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE button
        SET name = ?
        WHERE id = ?
    """, (new_name.strip(), id))

    conn.commit()
    conn.close()

    return {"success": True}
# =========================
# STARTUP
# =========================
def start_serial():
    connect_serial()

    if ser:
        threading.Thread(target=serial_loop, daemon=True).start()

        time_module.sleep(1)  # let serial stabilize
        sync_all_devices()   # <-- ADD THIS

    else:
        print("⚠️ Running without Arduino")

def sync_all_devices():
    print("🔄 Syncing all device states...")

    devices = Device.all()

    for d in devices:
        if d.pin_name:
            send_to_arduino(f"{d.pin_name}-S")
            time_module.sleep(0.05)  # small delay to avoid flooding


chatroom_bp = Blueprint("chatroom", __name__, template_folder="templates",url_prefix="/chatroom")

@chatroom_bp.route("/", methods=["GET"])
@login_required
def index():
    return render_template("chatroom.html")

# Single-speaker model recommended
TTS_MODEL_NAME = "tts_models/en/vctk/vits"
tts = TTS(TTS_MODEL_NAME)

# -----------------------------
# Text Chat Route
# -----------------------------
@chatroom_bp.route("/chat", methods=["POST"])
def chat():
    user_input = request.json.get("message")
    response, info, score = manager.handle_input(user_input)

    # Only generate audio if client explicitly wants it
    generate_audio = request.json.get("voice", False)
    audio_file_url = None

    if generate_audio:
        clean_tts_folder() 
        audio_filename = f"{uuid.uuid4()}.wav"
        audio_filepath = os.path.join(VOICE_FOLDER, audio_filename)
        tts.tts_to_file(text=response, file_path=audio_filepath,speaker="p225")
        audio_file_url = f"/chatroom/tts/{audio_filename}"
    return jsonify({
        "response": response,
        "audio": audio_file_url,  # None if not voice
        "intent": info,
        "score": float(score)
    })

# -----------------------------
# Voice Command Route
# -----------------------------
@chatroom_bp.route("/voice", methods=["POST"])
def voice_command():
    if "audio" not in request.files:
        return jsonify({"error": "No audio file"}), 400

    file = request.files["audio"]
    filename = f"{uuid.uuid4()}.wav"
    filepath = os.path.join(VOICE_FOLDER, filename)
    file.save(filepath)

    try:
        # 🔹 Speech to text
        result = whisper_model.transcribe(filepath)
        text = result["text"]
        print("🎤 Recognized:", text)

        # 🔹 NLP processing
        response, info, score = manager.handle_input(text)

        # 🔹 Generate TTS automatically for voice input
        clean_tts_folder() 
        audio_filename = f"{uuid.uuid4()}.wav"
        audio_filepath = os.path.join(VOICE_FOLDER, audio_filename)
        tts.tts_to_file(text=response, file_path=audio_filepath,speaker="p225")
        audio_file_url = f"/tts/{audio_filename}"

        # 🔹 Sync device state if needed
        if info:
            obj_name, _ = info
            for obj in manager.objects:
                if obj.name == obj_name:
                    socketio.emit("device_update", {
                        "device_id": obj.device.id,
                        "state": int(obj.state)
                    })
                    break

        return jsonify({
            "text": text,
            "response": response,
            "audio": audio_file_url,
            "intent": info,
            "score": float(score)
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500

    finally:
        if os.path.exists(filepath):
            os.remove(filepath)

# Folder where TTS files are stored
VOICE_FOLDER = "tts"  # or whatever you used

@chatroom_bp.route("/tts/<filename>")
def serve_tts(filename):
    return send_from_directory(VOICE_FOLDER, filename)

def clean_tts_folder():
    VOICE_FOLDER = "tts"
    for f in os.listdir(VOICE_FOLDER):
        if f.endswith(".wav"):
            try:
                os.remove(os.path.join(VOICE_FOLDER, f))
            except Exception as e:
                print("Error deleting file:", e)

def apply_action(actions, cam_id, name, event_type):
    """
    Executes DB actions and sends correct Arduino commands.
    FORMAT MUST MATCH: pin_name-state
    """

    if not actions:
        return

    for action in actions:

        # only execute matching event
        if action.event != event_type:
            continue

        device_id = action.device_id
        cmd_state = action.action  # ON / OFF / TOGGLE (from DB)

        device = Device.get_by_id(device_id)
        if not device:
            print(f"[ACTION ERROR] Device {device_id} not found")
            continue

        # ---------------- STATE RESOLUTION ----------------
        if cmd_state == "ON":
            state = 1
        elif cmd_state == "OFF":
            state = 0
        elif cmd_state == "TOGGLE":
            state = 0 if device.last_state else 1
        else:
            print(f"[ACTION ERROR] Unknown command {cmd_state}")
            continue

        # convert to Arduino protocol
        arduino_state = state_to_cmd(state)

        # FINAL FORMAT (YOUR SYSTEM)
        msg = f"{device.pin_name}-{arduino_state}"

        print(f"[ACTION] cam={cam_id} person={name} msg={msg}")

        send_to_arduino(msg)
CameraBlueprint = Blueprint(
    "CameraBlueprint",
    __name__,
    template_folder="templates",
    url_prefix="/camera",
    static_folder="static",
)

# ---------------- GLOBAL LOOP REGISTRY ----------------
camera_loops = {}   # Active CameraReceiverLoop objects
streams = {}        # Active TimelinePlayback objects keyed by camera id

# ---------------- EXTRA AI / ENROLLMENT STATE ----------------
camera_state = {}
reports = deque(maxlen=200)
last_seen = {}
DISAPPEAR_TIMEOUT = 20
enroll_state = {}

latest_enrollment_frame = None
latest_cam_id = None

# ---------------- CAMERA AUTO-START ----------------
def start_all_cameras():
    """Start all cameras in recording mode at app launch."""
    for cam in Camera.all():
        if cam.id not in camera_loops:
            loop = CameraReceiverLoop(cam.id)
            loop.start()
            camera_loops[cam.id] = loop
            print(f"[SYSTEM] Camera {cam.id} recording started on launch")

def get_or_create_loop(cam_id):
    """Start CameraReceiverLoop only if not already running."""
    if cam_id not in camera_loops:
        loop = CameraReceiverLoop(cam_id)
        loop.start()
        camera_loops[cam_id] = loop
        print(f"[AUTO START] Camera {cam_id}")
    return camera_loops[cam_id]

def force_detection(cam_id):
    cam_id = str(cam_id)

    if cam_id not in camera_state:
        camera_state[cam_id] = {}

    camera_state[cam_id]["mode"] = "detection"
    camera_state[cam_id]["enroll_name"] = None
    camera_state[cam_id]["url"] = f"/camera/stream/{cam_id}"

    print(f"[MODE SWITCH] Camera {cam_id} → detection")

def push_report(event_type, camera_id, name):
    report = {
        "time": time_module.strftime("%H:%M:%S"),
        "camera_id": camera_id,
        "name": name,
        "event": event_type,
    }
    reports.appendleft(report)

def disappearance_watcher():
    while True:
        now = time_module.time()
        to_remove = []

        for (cam_id, name), t in list(last_seen.items()):
            if now - t > DISAPPEAR_TIMEOUT:
                push_report("DISAPPEARED", cam_id, name)
                to_remove.append((cam_id, name))

        for k in to_remove:
            del last_seen[k]

        time_module.sleep(2)

threading.Thread(target=disappearance_watcher, daemon=True).start()

# ---------------- BLUEPRINT ROUTES ----------------

@CameraBlueprint.route("/")
@login_required
def index():
    cameras = Camera.all()
    return render_template("camera/index.html", cameras=cameras)

# Start a single camera (if not already running)
@CameraBlueprint.route("/start/<int:cam_id>")
def start_camera(cam_id):
    if cam_id in camera_loops:
        return jsonify({"message": "Camera already running"}), 400
    loop = CameraReceiverLoop(cam_id)
    loop.start()
    camera_loops[cam_id] = loop
    return jsonify({"message": f"Camera {cam_id} started"}), 200

# Stop a single camera (stop recording & TCP loop)
@CameraBlueprint.route("/stop/<int:cam_id>")
def stop_camera(cam_id):
    if cam_id not in camera_loops:
        return jsonify({"message": "Camera not running"}), 400
    loop = camera_loops.pop(cam_id)
    loop.stop()
    return jsonify({"message": f"Camera {cam_id} stopped"}), 200

# Live stream from a camera
@CameraBlueprint.route("/stream/<int:cam_id>")
def stream(cam_id):
    if cam_id not in camera_loops:
        return "Camera not running", 404
    loop = camera_loops[cam_id]
    return Response(
        loop.generate_stream(),
        mimetype="multipart/x-mixed-replace; boundary=frame"
    )

@CameraBlueprint.route("/allCamera", methods=["GET"])
def get_all_cameras():
    """
    Fetch all cameras and return their:
    ID, Room, Status, Access, Motion
    """
    cameras = Camera.all()
    data = []
    for cam in cameras:
        data.append({
            "id": cam.id,
            "room_id": Room.getName(cam.room_id),
            "status": cam.status,
            "access_level": cam.access_level,
            "motion_record": cam.motion_record
        })
    return jsonify({"cameras": data})

@CameraBlueprint.route("/status/<int:cam_id>")
def camera_status(cam_id):
    """
    Return the current running status of a camera.
    """
    if cam_id in camera_loops:
        return jsonify({"running": True}), 200
    else:
        return jsonify({"running": False}), 200

@CameraBlueprint.route("/status/all")
def all_camera_status():
    cameras = Camera.all()
    result = []
    for cam in cameras:
        result.append({
            "id": cam.id,
            "running": cam.id in camera_loops
        })
    return jsonify({"cameras": result})

# ---------------- PLAYBACK ROUTES ----------------
@CameraBlueprint.route("/playback/start/<int:cam_id>")
def playback_start(cam_id):
    """
    Initialize a playback session for a given camera and date.
    Does NOT stream frames yet — only prepares the TimelinePlayback object.
    """
    date_str = request.args.get("date")
    if not date_str:
        return jsonify({"error": "Missing date"}), 400

    try:
        playback_date = datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        return jsonify({"error": "Invalid date format (use YYYY-MM-DD)"}), 400

    speed = float(request.args.get("speed", 1.0))

    playback = TimelinePlayback(cam_id, playback_date, speed=speed)
    streams[cam_id] = playback
    print(f"[PLAYBACK] Camera {cam_id} started for date {date_str} at {speed}x speed.")
    return jsonify({"status": "started"}), 200

@CameraBlueprint.route("/playback/stream/<int:cam_id>")
def playback_stream(cam_id):
    """
    Stream MJPEG frames for the active playback session.
    """
    if cam_id not in streams:
        return "Playback not started", 404

    playback = streams[cam_id]

    def generate():
        for frame in playback.generator():
            _, buffer = cv2.imencode(".jpg", frame)
            yield (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n\r\n" +
                buffer.tobytes() + b"\r\n"
            )

    return Response(generate(), mimetype="multipart/x-mixed-replace; boundary=frame")

@CameraBlueprint.route("/playback/pause/<int:cam_id>")
def playback_pause(cam_id):
    if cam_id in streams:
        streams[cam_id].pause()
        print(f"[PLAYBACK] Camera {cam_id} paused")
        return jsonify({"status": "paused"}), 200
    return jsonify({"error": "Playback not found"}), 404

@CameraBlueprint.route("/playback/resume/<int:cam_id>")
def playback_resume(cam_id):
    if cam_id in streams:
        streams[cam_id].resume()
        print(f"[PLAYBACK] Camera {cam_id} resumed")
        return jsonify({"status": "resumed"}), 200
    return jsonify({"error": "Playback not found"}), 404

@CameraBlueprint.route("/playback/stop/<int:cam_id>")
def playback_stop(cam_id):
    if cam_id in streams:
        streams[cam_id].stop()
        streams.pop(cam_id, None)
        print(f"[PLAYBACK] Camera {cam_id} stopped")
        return jsonify({"status": "stopped"}), 200
    return jsonify({"error": "Playback not found"}), 404

@CameraBlueprint.route("/playback/speed/<int:cam_id>")
def playback_speed(cam_id):
    speed = float(request.args.get("speed", 1.0))
    if cam_id in streams:
        streams[cam_id].set_speed(speed)
        print(f"[PLAYBACK] Camera {cam_id} speed set to {speed}x")
        return jsonify({"status": "speed set", "speed": speed}), 200
    return jsonify({"error": "Playback not found"}), 404

@CameraBlueprint.route("/playback/status/<int:cam_id>")
def playback_status(cam_id):
    """
    Return the current playback status of a camera.
    """
    if cam_id in streams:
        playback = streams[cam_id]
        return jsonify({
            "running": not playback.stopped,
            "paused": playback.paused,
            "speed": playback.speed
        }), 200
    else:
        return jsonify({
            "running": False,
            "paused": False,
            "speed": 0
        }), 200

@CameraBlueprint.route("/playback/pause_all")
def playback_pause_all():
    if not streams:
        return jsonify({"error": "No active playback"}), 404

    for cam_id, playback in streams.items():
        playback.pause()
        print(f"[PLAYBACK] Camera {cam_id} paused")
    return jsonify({"status": "paused_all", "cameras": list(streams.keys())}), 200

@CameraBlueprint.route("/playback/resume_all")
def playback_resume_all():
    if not streams:
        return jsonify({"error": "No active playback"}), 404

    for cam_id, playback in streams.items():
        playback.resume()
        print(f"[PLAYBACK] Camera {cam_id} resumed")
    return jsonify({"status": "resumed_all", "cameras": list(streams.keys())}), 200

@CameraBlueprint.route("/playback/stop_all")
def playback_stop_all():
    if not streams:
        return jsonify({"error": "No active playback"}), 404

    stopped_cams = list(streams.keys())
    for cam_id in stopped_cams:
        streams[cam_id].stop()
        streams.pop(cam_id, None)
        print(f"[PLAYBACK] Camera {cam_id} stopped")

    return jsonify({"status": "stopped_all", "cameras": stopped_cams}), 200

@CameraBlueprint.route("/playback/speed_all")
def playback_speed_all():
    speed = float(request.args.get("speed", 1.0))
    if not streams:
        return jsonify({"error": "No active playback"}), 404

    for cam_id, playback in streams.items():
        playback.set_speed(speed)
        print(f"[PLAYBACK] Camera {cam_id} speed set to {speed}x")

    return jsonify({"status": "speed_set_all", "speed": speed, "cameras": list(streams.keys())}), 200

@CameraBlueprint.route("/playback/current_time")
def playback_current_time():
    """
    Return the current playback timestamp of any active camera.
    """
    if not streams:
        return jsonify({"error": "No active playback"}), 404

    playback = next(iter(streams.values()))

    return jsonify({
        "current_time": playback.cursor.isoformat(),
        "paused": playback.paused,
        "speed": playback.speed
    }), 200

@CameraBlueprint.route("/playback/jump", methods=["POST"])
def playback_jump_all():
    """
    Jump all active playback streams to a specific time.
    Expects JSON payload: { "time": "HH:MM:SS" }
    """
    data = request.get_json()
    if not data or "time" not in data:
        return jsonify({"error": "Missing time field"}), 400

    try:
        time_parts = list(map(int, data["time"].split(":")))
        if len(time_parts) != 3:
            raise ValueError("Time must be in HH:MM:SS format")
    except Exception as e:
        return jsonify({"error": f"Invalid time format: {e}"}), 400

    affected_cameras = 0

    for cam_id, playback in streams.items():
        if hasattr(playback, "cursor"):
            current_date = playback.cursor.date()
            playback.cursor = datetime.combine(
                current_date,
                time(hour=time_parts[0], minute=time_parts[1], second=time_parts[2])
            )
            affected_cameras += 1
            print(f"[PLAYBACK] Camera {cam_id} jumped to {playback.cursor}")

    return jsonify({
        "status": "jumped",
        "time": data["time"],
        "affected_cameras": affected_cameras
    }), 200

@CameraBlueprint.route("/playback/set_date", methods=["POST"])
def playback_set_date():
    data = request.get_json()
    if not data or "date" not in data:
        return jsonify({"error": "Missing date field"}), 400

    try:
        new_date = datetime.fromisoformat(data["date"]).date()
        start_time = None
        if "start_time" in data:
            time_parts = list(map(int, data["start_time"].split(":")))
            start_time = time(hour=time_parts[0], minute=time_parts[1], second=time_parts[2])
    except Exception as e:
        return jsonify({"error": f"Invalid date/time format: {e}"}), 400

    for cam_id, playback in streams.items():
        playback.set_date(new_date, start_time)

    return jsonify({"status": "date_changed", "new_date": data["date"], "affected_cameras": len(streams)}), 200

# ---------------- FRAME ROUTE ----------------
@CameraBlueprint.route("/frame/<int:cam_id>")
def fetch_recent_frame(cam_id):
    """
    Return the latest frame from the DVR/recorded camera.
    AI will grab it to run detection/enrollment.
    """
    cam = Camera.get(cam_id)
    if not cam:
        return jsonify({"error": "Camera not found"}), 404

    frame = cam.fetch_recent_frame()
    if frame is None:
        return jsonify({"error": "No recent frame available"}), 404

    ret, buffer = cv2.imencode(".jpg", frame)
    if not ret:
        return jsonify({"error": "Encoding failed"}), 500

    return Response(buffer.tobytes(), mimetype="image/jpeg")

# ---------------- EXISTING AI CAMERA STATUS ----------------
@CameraBlueprint.route("/ai/camera_status")
def ai_camera_status():
    cameras = Camera.all()

    def map_mode(access):
        if access == 0:
            return "standby"
        elif access == 1:
            return "detection"
        elif access == 2:
            return "enrollment"
        return "standby"

    return jsonify({
        str(cam.id): {
            "running": cam.id in camera_loops,
            "mode": map_mode(cam.access_level),
            "enroll_name": camera_state.get(str(cam.id), {}).get("enroll_name")  # ✅ ADD THIS
        }
        for cam in cameras
    })
# =====================================================
# ADDED ROUTES FROM YOUR SECOND APP
# =====================================================

@CameraBlueprint.route("/ui/status")
def ui_status():
    return jsonify(camera_state)

@CameraBlueprint.route("/set_mode/<int:cam_id>/<mode>")
def set_mode(cam_id, mode):
    cam_id_str = str(cam_id)

    if cam_id_str not in camera_state:
        camera_state[cam_id_str] = {}

    camera_state[cam_id_str]["mode"] = mode
    camera_state[cam_id_str]["url"] = f"/camera/stream/{cam_id}"

    cam = Camera.get(cam_id)
    if cam:
        if mode == "standby":
            cam.update_access_level(0)
        elif mode == "detection":
            cam.update_access_level(1)
        elif mode == "enrollment":
            cam.update_access_level(2)

    return jsonify(camera_state[cam_id_str])

@CameraBlueprint.route("/set_enroll/<int:cam_id>/<name>")
def set_enroll(cam_id, name):
    cam_id_str = str(cam_id)

    if cam_id_str not in camera_state:
        camera_state[cam_id_str] = {}

    camera_state[cam_id_str]["mode"] = "enrollment"
    camera_state[cam_id_str]["enroll_name"] = name
    camera_state[cam_id_str]["url"] = f"/camera/stream/{cam_id}"

    enroll_state[cam_id_str] = {
        "name": name,
        "count": 0,
        "total": 50,
        "status": "running",
        "ts": time_module.time()
    }

    cam = Camera.get(cam_id)
    if cam:
        cam.update_access_level(2)

    return jsonify(camera_state[cam_id_str])

@CameraBlueprint.route("/ai/report", methods=["POST"])
def report():
    data = request.json or {}

    cam_id = str(data.get("camera_id"))
    name = data.get("name")
    event_type = data.get("type")

    if not cam_id or not name or not event_type:
        return jsonify({"error": "missing fields"}), 400

    # ---------------- DETECTION ----------------
    if event_type == "detection":
        key = (cam_id, name)
        last_seen[key] = time_module.time()
        push_report("APPEARED", cam_id, name)

        camera_state.setdefault(cam_id, {})
        camera_state[cam_id]["mode"] = "detection"
        camera_state[cam_id]["enroll_name"] = None
        camera_state[cam_id]["url"] = f"/camera/stream/{cam_id}"

        # 🔥 FETCH ACTIONS ON APPEARANCE
        actions = Action.fetch_by_person_name_and_cam_id(name, cam_id)

        if actions:
            apply_action(actions, cam_id, name, "appearance")

    # ---------------- DISAPPEAR ----------------
    elif event_type == "disappear":
        push_report("DISAPPEARED", cam_id, name)

        # 🔥 FETCH ACTIONS ON DISAPPEARANCE
        actions = Action.fetch_by_person_name_and_cam_id(name, cam_id)

        if actions:
            apply_action(actions, cam_id, name, "disappearance")

    # ---------------- ENROLLMENT PROGRESS ----------------
    elif event_type == "enrollment_progress":
        count = int(data.get("count", 0))

        enroll_state[cam_id] = {
            "name": name,
            "count": count,
            "total": 50,
            "status": "running",
            "ts": time_module.time()
        }

        push_report("ENROLL_PROGRESS", cam_id, name)
        print("[ENROLL PROGRESS]", cam_id, name, count)

    # ---------------- ENROLLMENT COMPLETE ----------------
    elif event_type == "enrollment_complete":
        enroll_state[cam_id] = {
            "name": name,
            "count": 50,
            "total": 50,
            "status": "done",
            "ts": time_module.time()
        }

        push_report("ENROLL_COMPLETE", cam_id, name)
        print("[ENROLL COMPLETE]", cam_id, name)
        force_detection(cam_id)

    return jsonify({"status": "ok"})
@CameraBlueprint.route("/ai/get_reports")
def get_reports():
    return jsonify(list(reports))

@CameraBlueprint.route("/ai/frame_with_box", methods=["POST"])
def frame_with_box():
    global latest_enrollment_frame, latest_cam_id

    cam_id = request.form.get("camera_id")
    file = request.files.get("image")

    if file:
        img_bytes = file.read()
        latest_enrollment_frame = base64.b64encode(img_bytes).decode("utf-8")
        latest_cam_id = cam_id

    return jsonify({"status": "received"})

@CameraBlueprint.route("/ai/latest_enrollment_frame")
def latest_frame():
    return jsonify({
        "cam_id": latest_cam_id,
        "image": latest_enrollment_frame
    })

@CameraBlueprint.route("/ai/enroll_status")
def enroll_status():
    return jsonify(enroll_state)

@CameraBlueprint.route("/ai/enroll_progress", methods=["POST"])
def enroll_progress():
    data = request.json or {}

    cam_id = str(data.get("camera_id"))
    name = data.get("name")
    count = int(data.get("count", 0))

    enroll_state[cam_id] = {
        "name": name,
        "count": count,
        "total": 50,
        "status": "running",
        "ts": time_module.time()
    }

    print("[ENROLL PROGRESS]", cam_id, name, count)
    return jsonify({"status": "ok"})

@CameraBlueprint.route("/ai/enroll_complete", methods=["POST"])
def enroll_complete():

    data = request.json or {}

    cam_id = str(data.get("camera_id"))
    name = data.get("name")

    # -----------------------------
    # 1. CREATE PERSON HERE (FINAL STEP)
    # -----------------------------
    person_id = Person.create(name)

    # -----------------------------
    # 2. UPDATE ENROLL STATE
    # -----------------------------
    enroll_state[cam_id] = {
        "name": name,
        "person_id": person_id,
        "count": 50,
        "total": 50,
        "status": "done",
        "ts": time_module.time()
    }

    # -----------------------------
    # 3. LOG
    # -----------------------------
    print("[ENROLL COMPLETE]", cam_id, name, "-> person_id:", person_id)

    # -----------------------------
    # 4. SWITCH MODE BACK TO DETECTION
    # -----------------------------
    force_detection(cam_id)

    return jsonify({
        "status": "done",
        "person_id": person_id
    })

@CameraBlueprint.route("/ai")
@login_required
def index2():
    return render_template("index2.html")





def cleanup_old_records(limit=10):
    cameras = Camera.all()

    for cam in cameras:
        records = RecordedVideo.get_by_camera(cam.id)

        # SAFE SORT (handle None + string datetime)
        records.sort(key=lambda r: r.started_at or "")

        if len(records) > limit:
            to_delete = records[:-limit]

            for r in to_delete:
                try:
                    delete_record_and_file(r)
                    print(f"[CLEANUP] Deleted record {r.id} cam {cam.id}")
                except Exception as e:
                    print("Delete error:", e)   

def camera_record_cleanup_loop(interval=60, limit=10):
    while True:
        try:
            cleanup_old_records(limit)
        except Exception as e:
            print("[CLEANUP LOOP ERROR]", e)

        time_module.sleep(interval)

def start_camera_cleanup_thread():
    t = threading.Thread(
        target=camera_record_cleanup_loop,
        args=(60, 10),
        daemon=True
    )
    t.start()
    print("[INFO] Camera cleanup thread started")

VIDEO_FOLDER = os.path.join(os.path.dirname(__file__), "record")
os.makedirs(VIDEO_FOLDER, exist_ok=True)

def delete_record_and_file(record):
    try:
        if record.video_name:
            path = os.path.join(VIDEO_FOLDER, record.video_name)

            if os.path.exists(path):
                os.remove(path)

    except Exception as e:
        print("File delete error:", e)

    record.delete()
def start_all_cameras2():
    cameras = Camera.all()

    for cam in cameras:
        cam_id = cam.id

        if cam_id in camera_loops:
            print(f"[AUTO START] Camera {cam_id} already running")
            continue

        try:
            loop = CameraReceiverLoop(cam_id)
            loop.start()
            camera_loops[cam_id] = loop
            print(f"[AUTO START] Camera {cam_id} started")

        except Exception as e:
            print(f"[AUTO START ERROR] Camera {cam_id}: {e}")

@CameraBlueprint.route("/settings")
@login_required
def camera_settings():
    cameras = Camera.all()
    rooms = Room.all()

    rooms_json = [
        {"id": r.id, "name": r.name}
        for r in rooms
    ]

    return render_template(
        "settings.html",
        cameras=cameras,
        rooms=rooms,
        rooms_json=rooms_json
    )

@CameraBlueprint.route("/settings/edit", methods=["POST"])
def edit_camera():
    data = request.json

    cam_id = data.get("id")

    try:
        # =========================
        # CREATE NEW CAMERA
        # =========================
        if not cam_id:
            cam = Camera(
                room_id=data.get("room_id"),
                path=data.get("path", "record"),
                status=data.get("status", "inactive"),
                access_level=int(data.get("access_level", 0)),
                tcp_ip=data.get("tcp_ip"),
                tcp_port=data.get("tcp_port")
            )

            cam.save()
            return jsonify({"status": "ok", "message": "Camera created"})

        # =========================
        # UPDATE EXISTING CAMERA
        # =========================
        cam = Camera.get(cam_id)
        if not cam:
            return jsonify({"status": "error", "message": "Camera not found"}), 404

        cam.room_id = data.get("room_id", cam.room_id)
        cam.path = data.get("path", cam.path)
        cam.status = data.get("status", cam.status)
        cam.access_level = int(data.get("access_level", cam.access_level))
        cam.tcp_ip = data.get("tcp_ip", cam.tcp_ip)
        cam.tcp_port = data.get("tcp_port", cam.tcp_port)

        # use your DB update methods
        cam.update_status(cam.status)
        cam.update_access_level(cam.access_level)

        return jsonify({"status": "ok", "message": "Camera updated"})

    except Exception as e:
        return jsonify({"status": "error", "message": str(e)})

@CameraBlueprint.route("/api/camera/<int:cam_id>/delete", methods=["POST"])
def delete_camera(cam_id):
    cam = Camera.get(cam_id)

    if not cam:
        return jsonify({"status": "error", "message": "Not found"})

    cam.delete()

    return jsonify({"status": "ok"})

@app.route("/api/action/create", methods=["POST"])
def create_action():
        data = request.get_json()
        action_id = Action.create(
            cam_id=data.get("cam_id"),
            person_id=data.get("person_id"),
            device_id=data.get("device_id"),
            event=data.get("event"),
            action=data.get("action")
        )

        return jsonify({
            "status": "ok",
            "action_id": action_id
        })





@app.route("/api/action/<int:action_id>/update", methods=["POST"])
def update_action(action_id):
    data = request.get_json()

    try:
        Action.update(
            action_id=action_id,
            cam_id=data.get("cam_id"),
            person_id=data.get("person_id"),
            device_id=data.get("device_id"),
            event=data.get("event"),
            action=data.get("action")
        )

        return jsonify({"status": "ok"})

    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500
@app.route("/api/action/<int:action_id>/delete", methods=["POST"])
def delete_action(action_id):

    try:
        Action.delete(action_id)
        return jsonify({"status": "ok"})

    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500
    
@app.route("/api/actions", methods=["GET"])
def get_actions():

    actions = Action.all()

    return jsonify([
        {
            "id": a.id,
            "cam_id": a.cam_id,
            "person_id": a.person_id,
            "device_id": a.device_id,
            "event": a.event,
            "action": a.action,
            "created_at": a.created_at
        }
        for a in actions
    ])

@app.route("/actions")
@login_required
def actions_page():

    actions = Action.all()

    # You must also pass these from your DB/models
    # (replace with your real models if different)
    from Model.Camera import Camera
    from Model.Person import Person
    from Model.Device import Device

    cameras = Camera.all() if hasattr(Camera, "all") else []
    persons = Person.all() if hasattr(Person, "all") else []
    devices = Device.all() if hasattr(Device, "all") else []

    return render_template(
        "Action.html",
        actions=actions,
        cameras=cameras,
        persons=persons,
        devices=devices
    )

@app.route("/api/action/save", methods=["POST"])
def save_action():

    data = request.get_json()

    try:
        action_id = Action.upsert(
            action_id=data.get("id"),
            cam_id=data.get("cam_id"),
            person_id=data.get("person_id"),
            device_id=data.get("device_id") or None,
            event=data.get("event"),
            action=data.get("action")
        )

        return jsonify({
            "status": "ok",
            "id": action_id
        })

    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


app.register_blueprint(chatroom_bp)

app.register_blueprint(CameraBlueprint)

def launch_script(script_path="VisionScript.py", args=None):
    try:
        command = ["python3", script_path]

        if args:
            command.extend(args)

        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )

        return process  # you can use it later (pid, terminate, etc.)

    except Exception as e:
        print(f"Error launching script: {e}")
        return None
if __name__ == "__main__":
    start_serial()
    start_camera_cleanup_thread()
    start_all_cameras2()
    launch_script()
    socketio.run(app, host="0.0.0.0", port=5000)