# DrishtiNet — Zero-Hardware Predictive Blind-Spot Radar 

DrishtiNet is a browser-based, cooperative blind-spot warning proof of concept for **Theme 02: Protecting Two-Wheeler Riders and Pedestrians**. It turns existing smartphones and a lightweight Python WebSocket backend into a shared radar that projects short-range paths, computes Time-to-Collision (TTC), and delivers directional voice, vibration, and visual alerts without requiring roadside cameras or lidar.

---

## 1. Theme and Problem

### Theme
**Theme 02: Protecting Two-Wheeler Riders and Pedestrians**

### Problem Definition
At blind turns, narrow market streets, and unlit junctions, two-wheeler riders and pedestrians frequently enter a driver's blind spot right before a turn or lane merge. Standard mirrors and cameras do not warn early enough when a rider approaches from an occluded angle. Because vehicles and phones do not share short-range motion alerts, near-misses happen with almost no reaction time.

### Road Users, Context, and Harm
* **Who is affected:** Two-wheeler riders, pedestrians, and car/truck drivers.
* **Where and when:** Blind T-junctions, parked-vehicle bottlenecks, and unlit turns in towns like Koraput and similar semi-urban or campus roads—especially during rush hours, rain, and night visibility.

---

## 2. Solution Overview

DrishtiNet provides a zero-hardware PoC with three parts:
* **Mobile telemetry node (`static/client.html`):** Runs in a phone browser over HTTPS, sends `id`, `role`, `lat`, `lng`, `speed`, and `heading`, and plays voice/vibration/banner alerts.
* **Radar dashboard (`static/dashboard.html`):** Displays live peers, projected vectors, `Peers`, `Alerts/min`, connection status, and TTC alert cards.
* **Deterministic replay (`replay.py`):** Reproduces junction conflict scenarios for repeatable testing and judging.

### Proposed Solution & Novelty
* **In brief:** Streams live coordinates/headings over WebSockets, checks future positions every `0.5s` up to `2.5s` (`step in range(1, 6)`), and warns converging cars when predicted separation drops below `5.0 m`.
* **What is new compared to today:** Avoids expensive hardware in the PoC and pairs TTC future-path checks with relative bearing labels (`left`, `right`, `ahead`), per-pair cooldowns, and stationary/closing-distance gating instead of raw proximity rings.

### Road Safety Impact & Measurement
* **Target outcome:** Give drivers and riders a **1.5–3.0 s** heads-up before blind-spot conflicts.
* **How we measure it:**
  * Alert lead time (TTC and distance at trigger)
  * Alert rate (`Alerts/min` with cooldown filtering)
  * WebSocket round-trip and mobile HTTPS tunnel responsiveness

### Evidence & Feasibility
* **Evidence:** Simulated PoC results from `replay.py` (e.g., `2s` TTC at `2.9m` in junction replay) and multi-device local/HTTPS checks; **not** live crash-reduction or fatality claims. Field observations of occluded corners and mixed-speed traffic shaped the thresholds.
* **Feasibility:** Campus safety teams, fleet operators, or local pilot groups can deploy the backend first at near-zero hardware cost (existing laptops/phones + free/low-cost hosting). Future hardware nodes (e.g., ESP32 + GNSS/IMU) can feed the same `/ws` schema.

---

## 3. How It Works

### Architecture
1. Mobile clients connect to `wss://<ngrok-host>/ws` (or `ws://127.0.0.1:8000/ws` locally) and send telemetry every `250 ms`.
2. `main.py` (`FastAPI`) stores active peers in memory, prunes stale entries, and runs `check_conflicts()` using local meter projection (`to_xy`) and `relative_bearing_label()`.
3. `main.py` broadcasts `tick` payloads to `dashboard.html` viewers and `alert` messages to the target `car` socket.
4. `replay.py` drives deterministic car/bike trajectories through `/ws` for repeatable demos.

### Repository Layout
```text
DrishtiNet/
├── main.py
├── replay.py
├── requirements.txt
├── README.md
├── .gitignore
└── static/
    ├── client.html
    └── dashboard.html
