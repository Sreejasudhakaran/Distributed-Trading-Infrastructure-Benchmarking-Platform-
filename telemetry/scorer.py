def compute_composite_score(stats: dict, correctness: dict) -> float:
    """
    Composite score = weighted combination of:
    - Speed (p99 latency) — lower is better — 40% weight
    - Throughput (TPS) — higher is better — 30% weight
    - Correctness — higher is better — 30% weight

    All normalized to 0-100.
    """
    # Speed score — p99 under 50ms = 100, p99 over 500ms = 0
    p99 = stats.get("latency", {}).get("p99_ms", 500)
    speed_score = max(0, min(100, (500 - p99) / 450 * 100))

    # Throughput score — TPS over 1000 = 100, 0 TPS = 0
    tps = stats.get("tps", 0)
    throughput_score = min(100, tps / 10)

    # Correctness score — directly from validator
    correctness_score = correctness.get("correctness_score", 0)

    composite = (
        0.4 * speed_score +
        0.3 * throughput_score +
        0.3 * correctness_score
    )

    return round(composite, 2)