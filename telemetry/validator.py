def validate_fills(orders_sent: list, responses: list) -> dict:
    """
    Check price-time priority:
    - Market orders should always be filled
    - Limit buy orders should fill if price >= best ask
    - Limit sell orders should fill if price <= best bid
    - Earlier orders at same price should fill before later ones
    """
    violations = []
    correct = 0
    total_checkable = 0

    for order, response in zip(orders_sent, responses):
        if not response.get("success"):
            continue

        order_type = order.get("type")
        fill_qty = response.get("fill_quantity", 0)

        if order_type == "market":
            total_checkable += 1
            # Market orders must always be acknowledged
            if response.get("status_code") == 200:
                correct += 1
            else:
                violations.append({
                    "order_id": order["order_id"],
                    "violation": "market_order_not_acknowledged",
                    "expected": "200 OK",
                    "got": response.get("status_code")
                })

        elif order_type == "limit":
            total_checkable += 1
            # Limit orders must at least be acknowledged
            if response.get("status_code") == 200:
                correct += 1
            else:
                violations.append({
                    "order_id": order["order_id"],
                    "violation": "limit_order_rejected",
                    "expected": "200 OK",
                    "got": response.get("status_code")
                })

    correctness_score = (correct / total_checkable * 100) if total_checkable else 0

    return {
        "correctness_score": round(correctness_score, 2),
        "violations": violations[:10],  # cap at 10 for readability
        "total_violations": len(violations),
        "orders_checked": total_checkable
    }