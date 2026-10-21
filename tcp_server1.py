import socket
import cv2 # type: ignore
import struct
import time
import numpy as np # type: ignore

# ---------------- CONFIG ----------------
HOST = "127.0.0.1"
PORT = 9999

VIDEO_PATH = "video1.mp4"   # Path to your video file
FPS = 20
JPEG_QUALITY = 85

# ---------------- OPEN VIDEO ----------------
cap = cv2.VideoCapture(VIDEO_PATH)

if not cap.isOpened():
    raise RuntimeError(f"[SERVER] Cannot open video: {VIDEO_PATH}")

width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
print(f"[SERVER] Video opened: {width}x{height}")

# ---------------- SOCKET ----------------
server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
server_socket.bind((HOST, PORT))
server_socket.listen(1)

print(f"[SERVER] Streaming video on {HOST}:{PORT}")

# ---------------- MAIN LOOP ----------------
while True:
    print("[SERVER] Waiting for client...")
    conn, addr = server_socket.accept()
    print(f"[SERVER] Client connected: {addr}")

    try:
        last_time = 0

        while True:
            # FPS control
            now = time.time()
            if now - last_time < 1.0 / FPS:
                time.sleep(0.001)
                continue
            last_time = now

            ret, frame = cap.read()
            if not ret:
                print("[SERVER] Video ended, rewinding")
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)  # loop video
                continue

            # Encode frame
            success, jpeg = cv2.imencode(
                ".jpg",
                frame,
                [int(cv2.IMWRITE_JPEG_QUALITY), JPEG_QUALITY]
            )

            if not success:
                continue

            data = jpeg.tobytes()

            # Send: [size][frame]
            try:
                conn.sendall(struct.pack(">I", len(data)))
                conn.sendall(data)
            except (
                BrokenPipeError,
                ConnectionResetError,
                ConnectionAbortedError,
            ) as e:
                print(f"[SERVER] Client disconnected: {e}")
                break

    finally:
        conn.close()
        print("[SERVER] Connection closed")