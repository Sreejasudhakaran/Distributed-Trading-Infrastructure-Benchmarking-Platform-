import psycopg2
from psycopg2.extras import execute_values
import os

DB_CONFIG = {
    "dbname": "iicpc_telemetry",
    "user": "postgres",
    "password": os.getenv("DB_PASSWORD", "postgres"),
    "host": os.getenv("DB_HOST", "localhost"),
    "port": 5432
}

def get_conn():
    return psycopg2.connect(**DB_CONFIG)

def init_db():
    """Create tables if they don't exist."""
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS order_results (
            id SERIAL PRIMARY KEY,
            submission_id VARCHAR(64) NOT NULL,
            bot_id INTEGER NOT NULL,
            order_id VARCHAR(128) NOT NULL,
            order_type VARCHAR(16),
            side VARCHAR(8),
            price FLOAT,
            quantity INTEGER,
            latency_ms FLOAT NOT NULL,
            status_code INTEGER,
            success BOOLEAN NOT NULL,
            fill_price FLOAT,
            fill_quantity INTEGER,
            timestamp FLOAT NOT NULL,
            created_at TIMESTAMP DEFAULT NOW()
        );
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS submission_stats (
            submission_id VARCHAR(64) PRIMARY KEY,
            total_orders INTEGER DEFAULT 0,
            successful_orders INTEGER DEFAULT 0,
            failed_orders INTEGER DEFAULT 0,
            p50_ms FLOAT,
            p90_ms FLOAT,
            p99_ms FLOAT,
            max_tps FLOAT,
            correctness_score FLOAT DEFAULT 0,
            composite_score FLOAT DEFAULT 0,
            last_updated TIMESTAMP DEFAULT NOW()
        );
    """)

    # Index on submission_id + timestamp for fast time-series queries
    cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_submission_timestamp
        ON order_results(submission_id, timestamp);
    """)

    conn.commit()
    cur.close()
    conn.close()


def insert_results(submission_id: str, results: list):
    """Bulk insert order results."""
    conn = get_conn()
    cur = conn.cursor()

    rows = [(
        submission_id,
        r["bot_id"],
        r["order_id"],
        r.get("order_type"),
        r.get("side"),
        r.get("price"),
        r.get("quantity"),
        r["latency_ms"],
        r.get("status_code", 0),
        r["success"],
        r.get("fill_price"),
        r.get("fill_quantity"),
        r["timestamp"]
    ) for r in results]

    execute_values(cur, """
        INSERT INTO order_results
        (submission_id, bot_id, order_id, order_type, side, price,
         quantity, latency_ms, status_code, success, fill_price,
         fill_quantity, timestamp)
        VALUES %s
    """, rows)

    conn.commit()
    cur.close()
    conn.close()


def get_stats(submission_id: str) -> dict:
    """Compute live stats for a submission from raw data."""
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
        SELECT
            COUNT(*) as total,
            SUM(CASE WHEN success THEN 1 ELSE 0 END) as successful,
            PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY latency_ms) as p50,
            PERCENTILE_CONT(0.90) WITHIN GROUP (ORDER BY latency_ms) as p90,
            PERCENTILE_CONT(0.99) WITHIN GROUP (ORDER BY latency_ms) as p99,
            MIN(latency_ms) as min_lat,
            MAX(latency_ms) as max_lat
        FROM order_results
        WHERE submission_id = %s AND success = true
    """, (submission_id,))

    row = cur.fetchone()
    cur.close()
    conn.close()

    if not row or not row[0]:
        return {}

    total, successful, p50, p90, p99, min_lat, max_lat = row
    failed = total - successful

    return {
        "submission_id": submission_id,
        "total_orders": total,
        "successful": successful,
        "failed": failed,
        "success_rate": round(successful / total * 100, 2) if total else 0,
        "latency": {
            "p50_ms": round(p50, 2) if p50 else None,
            "p90_ms": round(p90, 2) if p90 else None,
            "p99_ms": round(p99, 2) if p99 else None,
            "min_ms": round(min_lat, 2) if min_lat else None,
            "max_ms": round(max_lat, 2) if max_lat else None
        }
    }