from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import asyncio
import httpx
from fleet import run_fleet

app = FastAPI()

TELEMETRY_URL = "http://telemetry:8002"

class LoadTestRequest(BaseModel):
    target_url: str
    submission_id: str          # added — ties results to a submission
    num_bots: int = 50
    orders_per_bot: int = 20

@app.post("/start-load-test")
async def start_load_test(req: LoadTestRequest):
    if req.num_bots > 1000:
        raise HTTPException(400, "Max 1000 bots")
    if req.orders_per_bot > 500:
        raise HTTPException(400, "Max 500 orders per bot")

    # Run the load test
    stats = await run_fleet(
        target_url=req.target_url,
        num_bots=req.num_bots,
        orders_per_bot=req.orders_per_bot
    )

    # Auto-ingest results into telemetry
    raw_results = stats.pop("raw_results", [])
    if raw_results:
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                await client.post(
                    f"{TELEMETRY_URL}/ingest",
                    json={
                        "submission_id": req.submission_id,
                        "results": raw_results
                    }
                )
        except Exception as e:
            stats["telemetry_error"] = str(e)

    return {"submission_id": req.submission_id, "stats": stats}

@app.get("/health")
async def health():
    return {"status": "ok"}