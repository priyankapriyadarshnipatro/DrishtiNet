# DrishtiNet

> **Seeing around blind spots with math and sound—no cameras, no roadside sensors.**

**DrishtiNet** is a zero-hardware blind-spot warning system for **two-wheeler riders and pedestrians** (Theme 02). It turns ordinary smartphones and a lightweight WebSocket server into a predictive **Time-to-Collision (TTC)** radar—projecting short future-path vectors instead of relying on raw proximity pings or expensive roadside hardware.



---

## Project Structure

```text
DrishtiNet/
├── main.py              # FastAPI + WebSocket backend, TTC & bearing logic
├── replay.py            # Deterministic junction replay (no phones required)
├── requirements.txt     # Python dependencies (fastapi, uvicorn, websockets)
├── README.md
└── static/
    ├── client.html      # Mobile/browser telemetry sender + voice alerts
    └── dashboard.html   # Live radar canvas + TTC alert log & metrics