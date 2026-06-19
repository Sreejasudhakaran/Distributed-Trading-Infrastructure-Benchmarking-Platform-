import asyncio
import json
import os
import psycopg2
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, HTMLResponse

app = FastAPI()

DB_CONFIG = {
    "dbname": "iicpc_telemetry",
    "user": "postgres",
    "password": os.getenv("DB_PASSWORD", "postgres"),
    "host": os.getenv("DB_HOST", "localhost"),
    "port": 5432
}

connected_clients: list[WebSocket] = []


def get_leaderboard() -> list:
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    cur.execute("""
        SELECT
            submission_id,
            COUNT(*) as total_orders,
            COUNT(*) FILTER (WHERE success) as successful,
            PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY latency_ms) as p50,
            PERCENTILE_CONT(0.90) WITHIN GROUP (ORDER BY latency_ms) as p90,
            PERCENTILE_CONT(0.99) WITHIN GROUP (ORDER BY latency_ms) as p99,
            ROUND(CAST(COUNT(*) FILTER (WHERE success) /
                GREATEST(SUM(latency_ms) FILTER (WHERE success) / 1000.0, 1.0)
                AS NUMERIC), 2) as tps
        FROM order_results
        WHERE success = true
        GROUP BY submission_id
        ORDER BY p99 ASC
        LIMIT 10
    """)
    rows = cur.fetchall()
    cur.close()
    conn.close()

    results = []
    for i, r in enumerate(rows):
        sub_id, total, successful, p50, p90, p99, tps = r
        speed_score = max(0, min(100, (500 - (p99 or 500)) / 450 * 100))
        throughput_score = min(100, float(tps or 0) / 10)
        composite = round(0.4 * speed_score + 0.3 * throughput_score + 0.3 * 100, 2)
        results.append({
            "rank": i + 1,
            "submission_id": sub_id,
            "p50_ms": round(float(p50), 2) if p50 else None,
            "p90_ms": round(float(p90), 2) if p90 else None,
            "p99_ms": round(float(p99), 2) if p99 else None,
            "tps": float(tps or 0),
            "total_orders": total,
            "successful": successful,
            "composite_score": composite
        })
    return results


async def broadcast_loop():
    while True:
        await asyncio.sleep(2)
        if not connected_clients:
            continue
        try:
            data = get_leaderboard()
            message = json.dumps({"type": "leaderboard_update", "data": data})
            dead = []
            for client in connected_clients:
                try:
                    await client.send_text(message)
                except Exception:
                    dead.append(client)
            for d in dead:
                connected_clients.remove(d)
        except Exception as e:
            print(f"Broadcast error: {e}")


@app.on_event("startup")
async def startup():
    asyncio.create_task(broadcast_loop())


# WebSocket MUST be registered before any mount
@app.websocket("/ws/leaderboard")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    connected_clients.append(websocket)
    try:
        data = get_leaderboard()
        await websocket.send_text(json.dumps({
            "type": "leaderboard_update",
            "data": data
        }))
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        if websocket in connected_clients:
            connected_clients.remove(websocket)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/")
async def serve_frontend():
    return FileResponse("/app/frontend/index.html")

# Static mount LAST — after all routes including websocket
from fastapi.staticfiles import StaticFiles
app.mount("/static", StaticFiles(directory="/app/frontend"), name="static")