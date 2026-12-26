import json
import math
import time
from pathlib import Path
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles

app = FastAPI(title="DrishtiNet")

peers: dict[str, dict] = {}
sockets: dict[str, WebSocket] = {}
viewers: set[WebSocket] = set()
COOLDOWN_SEC = 3.0


def to_xy(lat: float, lng: float, ref_lat: float, ref_lng: float) -> tuple[float, float]:
    r = 6371000.0
    x = math.radians(lng - ref_lng) * r * math.cos(math.radians(ref_lat))
    y = math.radians(lat - ref_lat) * r
    return x, y


def relative_bearing_label(car: dict, target: dict) -> str:
    cx, cy = to_xy(car["lat"], car["lng"], car["lat"], car["lng"])
    tx, ty = to_xy(target["lat"], target["lng"], car["lat"], car["lng"])
    angle_to_target = math.degrees(math.atan2(tx - cx, ty - cy)) % 360.0
    diff = (angle_to_target - car["heading"] + 540.0) % 360.0 - 180.0
    if abs(diff) < 35:
        return "ahead"
    return "right" if diff > 0 else "left"


def check_conflicts(now: float) -> list[dict]:
    cars = {k: v for k, v in peers.items() if v["role"] == "car" and now - v["ts"] < 2.0}
    vrus = {k: v for k, v in peers.items() if v["role"] != "car" and now - v["ts"] < 2.0}
    alerts: list[dict] = []

    for cid, c in cars.items():
        ref_lat, ref_lng = c["lat"], c["lng"]
        cx, cy = 0.0, 0.0
        crad = math.radians(c["heading"])
        cvx, cvy = c["speed"] * math.sin(crad), c["speed"] * math.cos(crad)

        for vid, v in vrus.items():
            vx, vy = to_xy(v["lat"], v["lng"], ref_lat, ref_lng)
            vrad = math.radians(v["heading"])
            vvx, vvy = v["speed"] * math.sin(vrad), v["speed"] * math.cos(vrad)

            for step in range(1, 6):
                t = step * 0.5
                dist = math.hypot(
                    (cx + cvx * t) - (vx + vvx * t),
                    (cy + cvy * t) - (vy + vvy * t),
                )
                if dist < 5.0:
                    key = f"{cid}->{vid}"
                    cooldowns = c.setdefault("cooldowns", {})
                    if now - cooldowns.get(key, 0.0) > COOLDOWN_SEC:
                        cooldowns[key] = now
                        alerts.append(
                            {
                                "car": cid,
                                "target": vid,
                                "role": v["role"],
                                "bearing": relative_bearing_label(c, v),
                                "ttc": t,
                                "dist": round(dist, 1),
                            }
                        )
                    break
    return alerts


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws.accept()
    uid = None
    try:
        while True:
            msg = json.loads(await ws.receive_text())
            if msg.get("type") == "viewer":
                viewers.add(ws)
                await ws.send_text(json.dumps({"type": "state", "peers": peers}))
                continue

            uid = msg["id"]
            sockets[uid] = ws
            prev_cooldowns = peers.get(uid, {}).get("cooldowns", {})
            peers[uid] = {
                "role": msg["role"],
                "lat": float(msg["lat"]),
                "lng": float(msg["lng"]),
                "speed": float(msg.get("speed", 0.0)),
                "heading": float(msg.get("heading", 0.0)),
                "ts": time.time(),
                "cooldowns": prev_cooldowns,
            }

            alerts = check_conflicts(time.time())
            tick_payload = json.dumps({"type": "tick", "peers": peers, "alerts": alerts})

            for vws in list(viewers):
                try:
                    await vws.send_text(tick_payload)
                except Exception:
                    viewers.discard(vws)

            for alert in alerts:
                car_ws = sockets.get(alert["car"])
                if car_ws:
                    try:
                        await car_ws.send_text(json.dumps({"type": "alert", "alert": alert}))
                    except Exception:
                        pass
    except WebSocketDisconnect:
        viewers.discard(ws)
        if uid:
            sockets.pop(uid, None)
            peers.pop(uid, None)


static_dir = Path(__file__).parent / "static"
static_dir.mkdir(exist_ok=True)
app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")