# AeroTrack

**Aerial-Guided Autonomous Ground Following System — EngEx 2025 Prototype**

AeroTrack is a working robotics prototype developed for **EngEx 2025** that combines computer vision, edge computing, embedded systems, and mobile robotics. Rather than limiting a drone to aerial observation, AeroTrack uses a bird's-eye drone video feed processed on an **NVIDIA Jetson AGX Xavier** to recognize a selected target person, track an **ESP32-based ground robot**, and guide the robot to follow that person in real time.

---
<img width="1345" height="1012" alt="DroidCam Robot Tracking Interface" src="https://github.com/user-attachments/assets/b90169c4-e0e8-44ca-b359-d2611c8d45e4" />

## Table of Contents

- [System Overview](#system-overview)
- [How It Works](#how-it-works)
- [System Architecture](#system-architecture)
- [Technical Highlights](#technical-highlights)
- [Hardware Components](#hardware-components)
- [ESP32 & TB6612FNG Wiring](#esp32--tb6612fng-wiring)
- [Software Stack](#software-stack)
- [Repository Structure](#repository-structure)
- [Installation & Setup](#installation--setup)
- [Usage](#usage)
- [Command Protocol](#command-protocol)
- [Tuning & Calibration](#tuning--calibration)
- [Design Notes & Limitations](#design-notes--limitations)
- [Roadmap](#roadmap)
- [Acknowledgments](#acknowledgments)

---

## System Overview

AeroTrack decouples high-level perception from low-level motor actuation across three platforms:

1. **Aerial Camera Platform (Drone):** Captures a live overhead view covering both the target person and the ground robot.
2. **Edge Vision & Control Node (NVIDIA Jetson AGX Xavier):** Runs GPU-accelerated face recognition and HSV color segmentation locally to compute tracking geometry and differential steering speeds.
3. **Ground Robot (ESP32 + TB6612FNG):** Hosts a Wi-Fi Access Point, receives real-time motor speed commands, and drives left/right DC motors to follow the target.

---

## How It Works

1. **Reference Target Encoding:** On startup, the Jetson loads a reference image (`target2.jpg`) and computes a facial embedding vector using InsightFace's `buffalo_s` model.
2. **Target Person Detection:** For each video frame from the aerial stream, InsightFace detects faces and computes cosine similarity against the reference embedding. The strongest match above `0.5` is labeled `TARGET FACE` and marked with a green bounding box.
3. **Ground Robot Detection:** Each frame is converted from BGR to HSV color space. A blue color mask (`[85, 80, 80]` to `[110, 255, 255]`) isolates the top-mounted blue marker on the rover. Contours under `500 px²` are ignored to filter background noise, and the largest valid contour is labeled `BLUE ROBOT`.
4. **Trajectory Line & Proportional Control:**
   - Once both the target and rover are detected, the controller establishes a virtual tracking line between their centers.
   - The rover's vertical position is projected onto this line to determine the ideal horizontal coordinate (`x_line`), yielding lateral error (`x_error`), longitudinal error (`y_error`), and Euclidean distance (`dist`).
   - If `dist < 100` px, the rover stops (`RM=0,LM=0`).
   - If `|x_error| > 10` px, proportional differential speeds (`rm = 50 - k * x_error`, `lm = 50 + k * x_error`) steer the rover back onto the line.
   - If horizontally aligned and `|y_error| > 10` px, the rover drives straight toward the target.
5. **Wireless Actuation:** Motor commands are transmitted over Wi-Fi to the ESP32 (`192.168.4.1`), which maps signed motor speeds to direction pins and PWM duty cycles on the TB6612FNG driver.

---

## System Architecture

```text
+---------------------------+     Live Video Stream     +-----------------------------------+
|    Aerial Drone Camera    | ------------------------> |      NVIDIA Jetson AGX Xavier     |
|   (Bird's-Eye IP Feed)    |   http://<cam-ip>:4747    |  - InsightFace (buffalo_s / CUDA) |
+---------------------------+                           |  - OpenCV HSV Marker Tracking     |
                                                        |  - Proportional Steering Control  |
                                                        +-----------------+-----------------+
                                                                          |
                                                          Wi-Fi Commands  |  GET /?cmd=RM=..,LM=..
                                                          (ESP32 AP: 192.168.4.1:80)
                                                                          v
                                                        +-----------------+-----------------+
                                                        |        ESP32 Ground Robot         |
                                                        |  - SoftAP ("ESP32-Robot")         |
                                                        |  - HTTP Command Parser            |
                                                        |  - TB6612FNG Dual Motor Driver    |
                                                        +-----------------------------------+
```

---

## Technical Highlights

- **Local Edge AI:** Real-time face recognition and tracking executed entirely on an NVIDIA Jetson AGX Xavier using CUDA acceleration.
- **Overhead Multi-Agent View:** Bird's-eye camera perspective tracks both the target person and ground rover in a shared 2D image plane.
- **Adaptable Marker Detection:** HSV-based blue marker tracking cleanly separates the rover from the environment and can be retuned for other marker colors or lighting conditions.
- **Proportional Differential Steering:** Adjustable gain (`k`), deadbands, stopping radius, and PWM speed caps allow tuning across indoor and outdoor surfaces.
- **Standalone Robot Network:** The ESP32 operates in SoftAP mode, requiring no external router for command transmission.

---

## Hardware Components

| Subsystem | Component | Purpose |
| :--- | :--- | :--- |
| **Edge Compute** | NVIDIA Jetson AGX Xavier | Runs InsightFace, OpenCV, and motion control locally |
| **Aerial Platform** | Quadcopter (CC3D Flight Controller) + Camera Stream | Supplies live bird's-eye video feed |
| **Rover Controller** | ESP32 Development Board | Hosts Wi-Fi AP, parses incoming commands, outputs PWM |
| **Motor Driver** | TB6612FNG Dual H-Bridge | Drives left and right DC motors with direction and speed control |
| **Robot Chassis** | 2WD / Differential-Drive Rover + Blue Top Marker | Mobile platform tracked visually from above |

---

## ESP32 & TB6612FNG Wiring

| TB6612FNG Pin | ESP32 GPIO | Description |
| :--- | :--- | :--- |
| `AIN1` | GPIO 26 | Left Motor (Channel A) Direction 1 |
| `AIN2` | GPIO 25 | Left Motor (Channel A) Direction 2 |
| `PWMA` | GPIO 27 | Left Motor (Channel A) PWM Speed |
| `BIN1` | GPIO 33 | Right Motor (Channel B) Direction 1 |
| `BIN2` | GPIO 32 | Right Motor (Channel B) Direction 2 |
| `PWMB` | GPIO 14 | Right Motor (Channel B) PWM Speed |
| `STBY` | GPIO 4 | Standby Control (`HIGH` = Enabled, `LOW` = Disabled) |
| `VCC` | `3V3` | Driver logic supply (3.3 V matches ESP32 GPIO logic levels) |
| `VM` | Motor Battery (`4.5V–13.5V`) | Dedicated motor power supply (do not power from ESP32 `3V3`) |
| `GND` | `GND` | Common ground shared between ESP32, driver, and battery |

---

## Software Stack

### Jetson AGX Xavier (Python)
- Python 3
- `opencv-python`
- `numpy` (`numpy<2.0` recommended for InsightFace compatibility)
- `insightface` (`buffalo_s` model pack)
- `onnxruntime-gpu` (`CUDAExecutionProvider` matching your JetPack/CUDA build)
- `requests`

### ESP32 Firmware (Arduino C++)
- Arduino IDE or PlatformIO with the **ESP32 Arduino Core**
- Built-in libraries: `WiFi.h`, `WebServer.h`

---

## Repository Structure

```text
AeroTrack/
├── jetson/
│   ├── tracker.py        # Vision pipeline, face/robot tracking, and control loop
│   └── target2.jpg       # Reference face image for the target person
├── esp32/
│   └── follower.ino      # ESP32 Wi-Fi AP, HTTP command handler, and TB6612FNG motor control
└── README.md
```

---

## Installation & Setup

### 1. Flash the ESP32 Ground Robot

1. Open `esp32/follower.ino` in the **Arduino IDE**.
2. Install the **ESP32** board package via Boards Manager if not already present.
3. Verify the SoftAP credentials in `follower.ino`:
   ```cpp
   const char* ssid = "ESP32-Robot";
   const char* password = "12345678";
   ```
4. Select your ESP32 board and serial port, then click **Upload**.
5. Open the Serial Monitor at `115200` baud to confirm the AP IP address (default: `192.168.4.1`).

### 2. Configure the NVIDIA Jetson AGX Xavier

1. Install the required Python packages (use the `onnxruntime-gpu` wheel built for your JetPack version):
   ```bash
   pip install "numpy<2.0" opencv-python insightface requests
   pip install onnxruntime-gpu
   ```
2. Place a clear, front-facing photo of the target person at the path referenced in `tracker.py`, or update `target_img_path`:
   ```python
   target_img_path = "/home/xavier/Documents/target2.jpg"
   ```
3. Configure the ESP32 endpoint and aerial camera video URL in `tracker.py`:
   ```python
   ESP32_URL = "[http://192.168.4.1](http://192.168.4.1)"
   cap = cv2.VideoCapture("[http://192.168.8.119:4747/video](http://192.168.8.119:4747/video)")
   ```

---

## Usage

1. **Power up the ESP32 rover** and verify the `ESP32-Robot` Wi-Fi network is active.
2. **Connect the Jetson AGX Xavier** to the rover's Wi-Fi network (and ensure network routing to the aerial camera stream).
3. **Start the overhead video feed** so both the rover and target person are visible in frame.
4. **Run the tracking script on the Jetson:**
   ```bash
   python3 jetson/tracker.py
   ```
5. Monitor the live OpenCV display window (`Face + Blue Robot Tracking`):
   - **Green Box (`TARGET FACE`):** Recognized target person
   - **Blue Box (`BLUE ROBOT`):** Detected ground robot
   - **Blue Line:** Virtual tracking path between robot and target
   - **Red Line:** Instantaneous horizontal correction vector (`x_error`)
   - **Distance Readout:** Current pixel distance to target
6. Press **`q`** in the display window to stop the rover (`RM=0,LM=0`) and close the program cleanly.

---

## Command Protocol

The ESP32 listens on port `80` at `/` for query strings in the format `/?cmd=<COMMAND>`.

| Command | Example URL | Behavior |
| :--- | :--- | :--- |
| `RM=<int>,LM=<int>` | `http://192.168.4.1/?cmd=RM=45,LM=55` | Enables driver (`STBY = HIGH`) and sets right (`RM`) and left (`LM`) motor speeds (`-85` to `85`) |
| `RM=0,LM=0` | `http://192.168.4.1/?cmd=RM=0,LM=0` | Stops both motors (`IN1 = LOW`, `IN2 = LOW`, `PWM = 0`) |
| `STOPALL` | `http://192.168.4.1/?cmd=STOPALL` | Pulls `STBY = LOW` to disable the TB6612FNG driver and zeroes both motors |

---

## Tuning & Calibration

Because lighting, floor reflectivity, and drone altitude change between venues, tune these parameters before deployment:

| Parameter | File | Default | Purpose |
| :--- | :--- | :--- | :--- |
| `sim > 0.5` | `tracker.py` | `0.5` | Cosine similarity threshold for positive target identification |
| `lower_blue` / `upper_blue` | `tracker.py` | `[85, 80, 80]` – `[110, 255, 255]` | HSV bounds for isolating the rover's blue marker |
| `cv2.contourArea(c) > 500` | `tracker.py` | `500` px² | Minimum marker contour size to reject false positives |
| `k` | `tracker.py` | `0.05` | Proportional gain controlling differential turn aggressiveness |
| `abs(x_error) > 10` | `tracker.py` | `10` px | Lateral alignment deadband |
| `dist < 100` | `tracker.py` | `100` px | Target arrival / stopping radius |
| `pwm > 85` | `follower.ino` | `85` (%) | Upper motor speed safety cap |
| `pwm < 10 && pwm > 0` | `follower.ino` | `30` (%) | Minimum PWM boost to overcome static motor friction |

---

## Design Notes & Limitations

- **Drone Autonomy Constraint:** Full onboard drone autonomy was evaluated during development, but the **CC3D** flight controller cannot run onboard computer vision or autonomous path-planning workloads. Consequently, the drone acts strictly as an aerial camera platform.
- **HTTP Transport in Current Prototype Code:** While the system design targets low-latency UDP control, the current prototype scripts in this repository use synchronous HTTP `GET` requests (`requests.get` and ESP32 `WebServer`) for straightforward debugging.
- **Initial Line Lock:** In the current `tracker.py` implementation, `initial_positions` is captured upon first mutual detection of the target and rover. Continuously updating the target endpoint as `target_face_center` moves is planned for full dynamic re-tracking.
- **Reverse Command String:** In `tracker.py`, the reverse branch currently emits `"BACKWARD"`, whereas `follower.ino` expects `RM=<val>,LM=<val>`. Update `"BACKWARD"` to `"RM=-30,LM=-30"` to enable reverse motion.

---

## Roadmap

- [ ] Replace HTTP `GET` requests with asynchronous **UDP** packets (`socket` on Jetson + `WiFiUDP` on ESP32) for lower control latency.
- [ ] Update the tracking line continuously on every frame where `target_face_center` is detected for dynamic moving-target tracking.
- [ ] Map reverse motion in `tracker.py` to `RM=-30,LM=-30` and adjust the ESP32 minimum PWM deadband (`pwm < 30`).
- [ ] Add heading/orientation estimation (e.g., dual-color marker or ArUco tag) for full 360° closed-loop yaw control.
- [ ] Upgrade the aerial platform from CC3D to a MAVLink-capable flight controller (e.g., Pixhawk) for autonomous drone tracking.

---

## Acknowledgments

Built as an engineering prototype for **EngEx 2025**.
