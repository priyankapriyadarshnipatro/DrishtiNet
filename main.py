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

            now_dist = math.hypot(cx - vx, cy - vy)
            if now_dist < 0.5 and c["speed"] < 0.5 and v["speed"] < 0.5:
                continue

            for step in range(1, 6):
                t = step * 0.5
                dist = math.hypot(
                    (cx + cvx * t) - (vx + vvx * t),
                    (cy + cvy * t) - (vy + vvy * t),
                )
                if dist < 5.0 and dist <= now_dist + 0.5:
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


PEER_TTL_SEC = 5.0


def prune_stale_peers(now: float) -> None:
    stale = [k for k, v in peers.items() if (now - v["ts"]) > PEER_TTL_SEC]
    for k in stale:
        peers.pop(k, None)
        sockets.pop(k, None)


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws.accept()
    uid = None
    is_viewer = False
    try:
        while True:
            msg = json.loads(await ws.receive_text())
            if msg.get("type") == "viewer":
                is_viewer = True
                viewers.add(ws)
                prune_stale_peers(time.time())
                await ws.send_text(json.dumps({"type": "state", "peers": peers}))
                continue

            uid = str(msg["id"]).strip()
            if not uid:
                continue

            old_ws = sockets.get(uid)
            if old_ws and old_ws is not ws:
                sockets.pop(uid, None)

            sockets[uid] = ws
            prev_cooldowns = peers.get(uid, {}).get("cooldowns", {})
            now = time.time()
            peers[uid] = {
                "role": msg.get("role", "car"),
                "lat": float(msg["lat"]),
                "lng": float(msg["lng"]),
                "speed": float(msg.get("speed", 0.0)),
                "heading": float(msg.get("heading", 0.0)),
                "ts": now,
                "cooldowns": prev_cooldowns,
            }

            prune_stale_peers(now)
            alerts = check_conflicts(now)
            safe_peers = {
                k: {kk: vv for kk, vv in v.items() if kk != "cooldowns"}
                for k, v in peers.items()
            }
            tick_payload = json.dumps({"type": "tick", "peers": safe_peers, "alerts": alerts})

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
                        sockets.pop(alert["car"], None)
    except WebSocketDisconnect:
        pass
    finally:
        if is_viewer:
            viewers.discard(ws)
        if uid and sockets.get(uid) is ws:
            sockets.pop(uid, None)
            peers.pop(uid, None)


static_dir = Path(__file__).parent / "static"
static_dir.mkdir(exist_ok=True)
app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")
