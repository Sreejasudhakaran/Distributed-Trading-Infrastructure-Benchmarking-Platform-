import asyncio
from bot import run_bot
import numpy as np

async def run_fleet(
    target_url: str,
    num_bots: int,
    orders_per_bot: int
) -> dict:
    results = []

    tasks = [
        run_bot(
            bot_id=i,
            target_url=target_url,
            num_orders=orders_per_bot,
            results=results
        )
        for i in range(num_bots)
    ]

    start_time = asyncio.get_event_loop().time()
    await asyncio.gather(*tasks)
    total_time = asyncio.get_event_loop().time() - start_time

    return compute_stats(results, total_time)


def compute_stats(results: list, total_time: float) -> dict:
    if not results:
        return {"error": "no results"}

    latencies = [r["latency_ms"] for r in results if r["success"]]
    total = len(results)
    successful = len([r for r in results if r["success"]])

    if not latencies:
        return {
            "total_orders": total,
            "successful": 0,
            "failed": total,
            "tps": 0,
            "raw_results": results      # ← added
        }

    latencies_sorted = sorted(latencies)

    return {
        "total_orders": total,
        "successful": successful,
        "failed": total - successful,
        "success_rate": round(successful / total * 100, 2),
        "tps": round(successful / total_time, 2),
        "latency": {
            "p50_ms": round(np.percentile(latencies_sorted, 50), 2),
            "p90_ms": round(np.percentile(latencies_sorted, 90), 2),
            "p99_ms": round(np.percentile(latencies_sorted, 99), 2),
            "min_ms": round(min(latencies), 2),
            "max_ms": round(max(latencies), 2)
        },
        "raw_results": results          # ← added
    }