from fastapi import FastAPI
from pydantic import BaseModel
import asyncio
import random

app = FastAPI()

class Order(BaseModel):
    order_id: str
    type: str
    side: str
    price: float
    quantity: int
    timestamp: float

@app.post("/order")
async def receive_order(order: Order):
    # Simulate processing time (1-5ms)
    await asyncio.sleep(random.uniform(0.001, 0.005))
    return {
        "status": "acknowledged",
        "order_id": order.order_id,
        "filled": order.quantity if order.type == "market" else 0
    }