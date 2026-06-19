from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from db import init_db, insert_results, get_stats
from validator import validate_fills
from scorer import compute_composite_score
from typing import List
from fastapi import Request

app = FastAPI()

@app.on_event("startup")
async def startup():
    init_db()

class OrderResult(BaseModel):
    bot_id: int
    order_id: str
    order_type: str = "limit"
    side: str = "buy"
    price: float = 100.0
    quantity: int = 1
    latency_ms: float
    status_code: int
    success: bool
    fill_price: float = None
    fill_quantity: int = None
    timestamp: float

    class Config:
        extra = "ignore"    # ← add this line — ignores unknown fields

class IngestRequest(BaseModel):
    submission_id: str
    results: List[OrderResult]
    orders_sent: List[dict] = []
    responses: List[dict] = []


@app.post("/ingest-debug")
async def ingest_debug(request: Request):
    body = await request.json()
    # Show first result to see what fields are coming in
    if body.get("results"):
        return {"first_result_fields": list(body["results"][0].keys())}
    return {"body_keys": list(body.keys())}

@app.post("/ingest")
async def ingest(req: IngestRequest):
    if not req.results:
        raise HTTPException(400, "No results to ingest")

    # Store raw results
    insert_results(req.submission_id, [r.dict() for r in req.results])

    # Validate correctness
    validation = validate_fills(req.orders_sent, req.responses)

    # Get updated stats
    stats = get_stats(req.submission_id)

    # Compute composite score
    score = compute_composite_score(stats, validation)

    return {
        "submission_id": req.submission_id,
        "ingested": len(req.results),
        "validation": validation,
        "stats": stats,
        "composite_score": score
    }


@app.get("/stats/{submission_id}")
async def get_submission_stats(submission_id: str):
    stats = get_stats(submission_id)
    if not stats:
        raise HTTPException(404, "Submission not found")
    return stats


@app.get("/leaderboard")
async def leaderboard():
    """Top 10 submissions by composite score."""
    from db import get_conn
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT submission_id, composite_score, p99_ms, max_tps
        FROM submission_stats
        ORDER BY composite_score DESC
        LIMIT 10
    """)
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return [
        {
            "rank": i+1,
            "submission_id": r[0],
            "composite_score": r[1],
            "p99_ms": r[2],
            "tps": r[3]
        }
        for i, r in enumerate(rows)
    ]


@app.get("/health")
async def health():
    return {"status": "ok"}