import cv2
import numpy as np
from insightface.app import FaceAnalysis
import requests
import math

ESP32_URL = "http://192.xxxxxxx"
k = 0.05

def send_command(cmd):
    try:
        requests.get(f"{ESP32_URL}/?cmd={cmd}", timeout=0.2)
        print("Sent:", cmd)
    except Exception as e:
        print("Error sending:", e)

face_app = FaceAnalysis(name='buffalo_s', providers=['CUDAExecutionProvider'])
face_app.prepare(ctx_id=0, det_size=(640,640))

target_img_path = "/home/xavier/Documents/target2.jpg"
target_img = cv2.imread(target_img_path)
if target_img is None:
    print(f"Error: target image not found at {target_img_path}")
    exit()

target_faces = face_app.get(target_img)
if len(target_faces) == 0:
    print("No face found in target.jpg")
    exit()
target_embedding = target_faces[0].embedding

cap = cv2.VideoCapture("http://192.xxxxxxxxx/video")

initial_positions = None

while True:
    ret, frame = cap.read()
    if not ret or frame is None or frame.size == 0:
        continue

    target_face_center = None
    blue_center = None

    try:
        faces = face_app.get(frame)
    except Exception as e:
        print("Face detection skipped:", e)
        faces = []

    best_sim = 0
    for face in faces:
        emb = face.embedding
        sim = np.dot(target_embedding, emb) / (np.linalg.norm(target_embedding)*np.linalg.norm(emb))
        if sim > 0.5 and sim > best_sim:
            best_sim = sim
            x1, y1, x2, y2 = face.bbox.astype(int)
            target_face_center = ((x1+x2)//2, (y1+y2)//2)
            cv2.rectangle(frame, (x1,y1), (x2,y2), (0,255,0), 2)
            cv2.putText(frame, "TARGET FACE", (x1, y1-10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0,255,0), 2)

    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    lower_blue = np.array([85,80,80])
    upper_blue = np.array([110,255,255])
    mask = cv2.inRange(hsv, lower_blue, upper_blue)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if contours:
        c = max(contours, key=cv2.contourArea)
        if cv2.contourArea(c) > 500:
            bx, by, bw, bh = cv2.boundingRect(c)
            blue_center = (bx+bw//2, by+bh//2)
            cv2.rectangle(frame, (bx,by), (bx+bw,by+bh), (255,0,0), 2)
            cv2.putText(frame, "BLUE ROBOT", (bx, by-10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255,0,0), 2)

    if initial_positions is None and target_face_center and blue_center:
        initial_positions = (target_face_center, blue_center)

    if initial_positions:
        cv2.line(frame, initial_positions[1], initial_positions[0], (255,0,0), 2)

    if initial_positions and blue_center:
        (x_start, y_start) = initial_positions[1]
        (x_end, y_end) = initial_positions[0]

        if y_end != y_start:
            slope = (x_end - x_start) / (y_end - y_start)
        else:
            slope = 0

        x_line = x_start + slope * (blue_center[1] - y_start)

        x_error = x_line - blue_center[0]
        y_error = y_end - blue_center[1]

        dist = math.sqrt((x_end - blue_center[0])**2 + (y_end - blue_center[1])**2)

        cv2.putText(frame, f"Distance: {int(dist)} px",
                    (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0,0,255), 2)

        cmd = ""
        rm, lm = 0, 0
        if dist < 100:
            cmd = "RM=0,LM=0"
        elif abs(x_error) > 10:
            if x_error > 0:
                rm = int(50 - k * x_error)
                lm = int(50 + k * x_error)
                cmd = f"RM={rm},LM={lm}"
            else:
                rm = int(50 - k * x_error)
                lm = int(50 + k * x_error)
                cmd = f"RM={rm},LM={lm}"
        elif abs(y_error) > 10:
            if y_error < 0:
                cmd = f"RM=30,LM=30"
            else:
                cmd = "BACKWARD"

        print(f"x_error={x_error:.2f}, y_error={y_error:.2f}, dist={dist:.2f}")

        if cmd:
            send_command(cmd)

        cv2.line(frame, blue_center, (int(x_line), blue_center[1]), (0,0,255), 2)

    cv2.imshow("Face + Blue Robot Tracking", frame)
    key = cv2.waitKey(1) & 0xFF
    if key == ord('q'):
        send_command("RM=0,LM=0")
        break

cap.release()
cv2.destroyAllWindows()
```[cite: 5]