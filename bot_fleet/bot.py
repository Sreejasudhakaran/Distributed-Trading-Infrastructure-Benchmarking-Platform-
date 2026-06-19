import asyncio
import aiohttp
import random
import time

ORDER_TYPES = ["limit", "market", "cancel"]

async def run_bot(
    bot_id: int,
    target_url: str,
    num_orders: int,
    results: list
):
    """
    Single bot — sends num_orders to the exchange and records latency.
    """
    async with aiohttp.ClientSession() as session:
        for i in range(num_orders):
            order = generate_order(bot_id, i)
            start = time.perf_counter()
            try:
                async with session.post(
                    f"{target_url}/order",
                    json=order,
                    timeout=aiohttp.ClientTimeout(total=5)
                ) as resp:
                    latency_ms = (time.perf_counter() - start) * 1000
                    results.append({
                        "bot_id": bot_id,
                        "order_id": order["order_id"],
                        "order_type": order["type"],        # was missing
                        "side": order["side"],              # was missing
                        "price": order["price"],            # was missing
                        "quantity": order["quantity"],      # was missing
                        "latency_ms": latency_ms,
                        "status_code": resp.status,         # was "status"
                        "success": resp.status == 200,
                        "timestamp": order["timestamp"]     # was missing
                    })
            except Exception as e:
                latency_ms = (time.perf_counter() - start) * 1000
                results.append({
                        "bot_id": bot_id,
                        "order_id": order["order_id"],
                        "order_type": order["type"],
                        "side": order["side"],
                        "price": order["price"],
                        "quantity": order["quantity"],
                        "latency_ms": latency_ms,
                        "status_code": 0,
                        "success": False,
                        "timestamp": order["timestamp"]
                    })
            # Small random delay between orders — simulates real market
            await asyncio.sleep(random.uniform(0.01, 0.05))


def generate_order(bot_id: int, seq: int) -> dict:
    order_type = random.choice(ORDER_TYPES)
    return {
        "order_id": f"bot{bot_id}_seq{seq}",
        "type": order_type,
        "side": random.choice(["buy", "sell"]),
        "price": round(random.uniform(90, 110), 2),
        "quantity": random.randint(1, 100),
        "timestamp": time.time()
    }