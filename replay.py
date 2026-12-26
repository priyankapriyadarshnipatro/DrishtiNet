import asyncio
import json
import math
import websockets

BASE_LAT, BASE_LNG = 20.2961, 85.8245

def offset_latlng(lat, lng, dx_m, dy_m):
    dlat = dy_m / 110540.0
    dlng = dx_m / (111320.0 * math.cos(math.radians(lat)))
    return lat + dlat, lng + dlng

async def run():
    uri = "ws://localhost:8000/ws"
    async with websockets.connect(uri) as car_ws, websockets.connect(uri) as bike_ws:
        for step in range(25):
            t = step * 0.2
            car_lat, car_lng = offset_latlng(BASE_LAT, BASE_LNG, 0.0, t * 12.0)
            bike_lat, bike_lng = offset_latlng(BASE_LAT, BASE_LNG, -24.0 + t * 11.0, 26.0)
            await car_ws.send(json.dumps({
                "id": "car-1", "role": "car", "lat": car_lat, "lng": car_lng, "speed": 12.0, "heading": 0.0
            }))
            await bike_ws.send(json.dumps({
                "id": "bike-1", "role": "bike", "lat": bike_lat, "lng": bike_lng, "speed": 11.0, "heading": 90.0
            }))
            await asyncio.sleep(0.2)

asyncio.run(run())
