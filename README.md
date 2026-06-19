# Distributed Trading Infrastructure Benchmarking Platform
### IICPC Summer Hackathon 2026

A production-grade distributed platform that stress-tests contestant-submitted trading engines — evaluating them on latency, throughput, and correctness under simulated HFT-scale load.

---

## Architecture

```
Contestant submits .cpp
        │
        ▼
┌─────────────────────┐
│  Submission Service  │  Port 8000
│  (Component 1)       │  ── Compiles C++ inside isolated Docker sandbox
│                      │  ── cgroup limits: 1 CPU, 256MB RAM, 64 PIDs
│                      │  ── Read-only filesystem, tmpfs /tmp
└────────┬────────────┘
         │ triggers after 3s
         ▼
┌─────────────────────┐
│    Bot Fleet         │  Port 8001
│  (Component 2)       │  ── 1000 concurrent asyncio bots
│                      │  ── Sends FIX-style Limit/Market/Cancel orders
│                      │  ── Records per-order latency in milliseconds
└────────┬────────────┘
         │ auto-ingests results
         ▼
┌─────────────────────┐
│    Telemetry         │  Port 8002
│  (Component 3)       │  ── PostgreSQL time-series storage
│                      │  ── PERCENTILE_CONT for p50/p90/p99 (server-side)
│                      │  ── Composite scoring: 40% speed + 30% TPS + 30% correctness
└────────┬────────────┘
         │ queried every 2s
         ▼
┌─────────────────────┐
│  Live Leaderboard    │  Port 8003
│  (Component 4)       │  ── WebSocket broadcast to all connected browsers
│                      │  ── Real-time ranking by composite score
│                      │  ── p99 colour coding: green < 100ms, red > 300ms
└─────────────────────┘
```

---

## Quick Start

### Prerequisites
- Docker Desktop
- Docker Compose

### Run the platform

```bash
git clone https://github.com/Sreejasudhakaran/Distributed-Trading-Infrastructure-Benchmarking-Platform-.git
cd Distributed-Trading-Infrastructure-Benchmarking-Platform-
docker-compose up --build
```

Open **http://localhost:8003** for the live leaderboard.

---

## Submit a Trading Engine

Write a C++ exchange that listens on port 8080 and accepts POST `/order` requests:

```bash
curl -X POST http://localhost:8000/submit \
  -F "file=@your_exchange.cpp"
```

Returns:
```json
{
  "status": "running",
  "submission_id": "e8798063",
  "container_id": "47ed34736750",
  "host_port": "60685"
}
```

Within 10 seconds, your submission appears on the leaderboard ranked by p99 latency.

---

## Contestant Exchange Format

Your C++ binary must:
- Listen on **port 8080**
- Accept `POST /order` with JSON body:

```json
{
  "order_id": "bot1_seq0",
  "type": "limit",
  "side": "buy",
  "price": 99.50,
  "quantity": 10,
  "timestamp": 1234567890.0
}
```

- Return HTTP 200 with acknowledgment:

```json
{
  "status": "acknowledged",
  "order_id": "bot1_seq0",
  "filled": 0
}
```

---

## Scoring

```
Composite Score = 0.4 × Speed + 0.3 × Throughput + 0.3 × Correctness

Speed       = normalised p99 latency  (p99 < 50ms → 100pts, p99 > 500ms → 0pts)
Throughput  = TPS / 10                (capped at 100pts)
Correctness = % of orders acknowledged correctly
```

---

## Components

### Component 1 — Submission & Sandboxing Engine
- Accepts `.cpp` file uploads via REST API
- Compiles inside a fresh Docker image per submission
- Runs with strict isolation: `--cpus=1.0`, `--memory=256m`, `--pids-limit=64`, `--read-only`
- Auto-triggers load test after 3s startup delay

### Component 2 — Distributed Bot Fleet
- 1000 concurrent bots via Python asyncio + aiohttp
- Sends randomised Limit, Market, and Cancel orders
- Records per-order latency with `time.perf_counter()` precision
- Auto-ingests results into telemetry on completion

### Component 3 — Telemetry & Validation Ingester
- Bulk inserts via `execute_values` (single round-trip for 1000 rows)
- `PERCENTILE_CONT` computed in PostgreSQL — no Python-side sorting
- Correctness validator checks order acknowledgment integrity
- Composite score computed per submission on ingest

### Component 4 — Real-Time Leaderboard
- WebSocket broadcast loop pushes updates every 2 seconds
- Vanilla JS frontend — no framework dependencies
- Auto-reconnects on disconnect with 3s backoff
- Rankings update live as new submissions complete

---

## Tech Stack

| Layer | Technology |
|---|---|
| Language | Python 3.11, C++ |
| API Framework | FastAPI + Uvicorn |
| Async HTTP | aiohttp (bot fleet), httpx (inter-service) |
| Database | PostgreSQL 15 |
| Containerisation | Docker, Docker Compose |
| Frontend | Vanilla JS, WebSockets |
| Sandboxing | Linux cgroups via Docker runtime |

---

## Performance Results

| Metric | Best Submission | Notes |
|---|---|---|
| p50 latency | 30.66ms | Top submission |
| p99 latency | 154.46ms | Top submission |
| Peak TPS | 26.63 | Orders/second sustained |
| Orders per test | 1000 | 50 bots × 20 orders |
| Success rate | 100% | All submissions |

---

## Project Structure

```
├── submission-service/     # Component 1 — sandbox + compile
│   ├── main.py
│   ├── sandbox.py
│   ├── compiler/
│   │   └── Dockerfile.sandbox
│   └── Dockerfile
├── bot_fleet/              # Component 2 — load generator
│   ├── main.py
│   ├── bot.py
│   ├── fleet.py
│   └── Dockerfile
├── telemetry/              # Component 3 — metrics storage
│   ├── main.py
│   ├── db.py
│   ├── validator.py
│   ├── scorer.py
│   └── Dockerfile
├── leaderboard/            # Component 4 — live dashboard
│   ├── main.py
│   ├── frontend/
│   │   └── index.html
│   └── Dockerfile
└── docker-compose.yml
```

---

## Author

**Sreeja Thati**
B.Tech CSE (AI & ML) — VNR Vignana Jyothi Institute of Engineering & Technology
[GitHub](https://github.com/Sreejasudhakaran) | [LinkedIn](https://www.linkedin.com/in/sreeja-thati-85905a394)