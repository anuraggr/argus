<p align="center">
  <h1 align="center">Argus</h1>
  <p align="center">Crawl · Index · Search</p>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.12+-blue?logo=python&logoColor=white" alt="Python 3.12+" />
  <img src="https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/PostgreSQL-16-336791?logo=postgresql&logoColor=white" alt="PostgreSQL" />
  <img src="https://img.shields.io/badge/Redis-7-DC382D?logo=redis&logoColor=white" alt="Redis" />
  <img src="https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white" alt="Docker" />
  <img src="https://img.shields.io/badge/tests-18%20passing-brightgreen" alt="Tests" />
</p>

<p align="center">
  <a href="https://argus-live.onrender.com"><strong>Live demo</strong></a>
  ·
  <a href="https://anuraggr.github.io/argus/">Start page (demo or source)</a>
</p>

---

Argus is a backend system that crawls websites, indexes their content, and exposes it through a search API. It's built around a decoupled worker architecture — the API server accepts crawl requests and the worker processes them off a Redis queue.

The focus is on **clean architecture and solid engineering patterns**, not feature count.

---

## Architecture

```
┌─────────────────┐       ┌──────────────────┐       ┌──────────────────┐
│   FastAPI API    │       │   Redis          │       │   PostgreSQL     │
│                  │◄─────►│  Task queues     │       │   Jobs / Pages   │
│  POST /crawl     │       │  Dedup sets      │       │   Links          │
│  GET  /jobs/:id  │       │  Pending counter │       │   GIN FTS index  │
│  GET  /search    │       │  Search cache    │       │                  │
│  GET  /health    │       │  Rate limiter    │       │                  │
│  GET  /metrics   │       │  DLQ             │       │                  │
└─────────────────┘       └────────┬─────────┘       └────────▲─────────┘
                                   │                          │
                          ┌────────▼─────────┐                │
                          │  Crawler Worker  │────────────────┘
                          │                  │
                          │  Fetch → Parse   │
                          │  Extract links   │
                          │  Store in PG     │
                          └──────────────────┘
```

---

## What's in it

- **Async REST API** — FastAPI + Pydantic v2, versioned under `/api/v1/`
- **Task queue** — Redis RPUSH/BLPOP with a separate high-priority queue
- **Job completion tracking** — per-job pending counter in Redis; status flips to `completed` only when the last task finishes
- **URL dedup** — Redis `SADD` for O(1) visited checks per job
- **Full-text search** — PostgreSQL `tsvector` + GIN index, ranked with `ts_rank_cd`
- **Search cache** — Redis with TTL
- **Rate limiting** — sliding window per IP using Redis sorted sets
- **Robots.txt** — fetched async, cached in Redis
- **Retry logic** — exponential backoff with jitter on transient failures
- **DLQ** — failed tasks get pushed to a dead letter queue for inspection
- **Metrics** — Prometheus counters/histograms/gauges at `/metrics`
- **Health checks** — probes Postgres + Redis connectivity
- **Migrations** — Alembic with async engine support
- **Containerized** — Docker Compose with health checks and dependency ordering

---

## Stack

| | |
|---|---|
| Language | Python 3.12+ |
| Framework | FastAPI |
| Database | PostgreSQL 16 (asyncpg) |
| Cache / Queue | Redis 7 |
| ORM | SQLAlchemy (async) |
| Validation | Pydantic v2 |
| HTTP Client | httpx |
| HTML Parser | BeautifulSoup4, lxml |
| Migrations | Alembic |
| Containers | Docker Compose |
| Tests | pytest, pytest-asyncio |

---

## Getting started

### Prerequisites

- Docker & Docker Compose

### Setup

```bash
git clone https://github.com/yourusername/argus.git
cd argus
cp .env.example .env
docker compose up --build -d
docker compose exec web alembic upgrade head
```

This starts 4 containers:

| Container | Role | Port |
|---|---|---|
| `argus_web` | API server | `8000` |
| `argus_worker` | Crawl worker | — |
| `argus_db` | PostgreSQL | `5433` |
| `argus_redis` | Redis | `6379` |

### Verify

```bash
curl http://localhost:8000/api/v1/health
```

---

## API usage

### Submit a crawl

```bash
curl -X POST http://localhost:8000/api/v1/crawl \
  -H "Content-Type: application/json" \
  -d '{"url": "https://news.ycombinator.com", "depth": 2}'
```

### Check job status

```bash
curl http://localhost:8000/api/v1/jobs/{job_id}
```

Status goes `queued` → `running` → `completed`. The `pages_crawled` counter stabilizes once the job finishes.

### Search

```bash
curl "http://localhost:8000/api/v1/search?q=python&limit=5"
```

### Metrics

```bash
curl http://localhost:8000/metrics
```

---

## Project layout

```
argus/
├── app/
│   ├── main.py
│   ├── api/
│   │   ├── middleware/rate_limit.py
│   │   └── v1/endpoints/
│   │       ├── health.py
│   │       ├── jobs.py
│   │       ├── search.py
│   │       └── metrics.py
│   ├── core/                   # config, logging, prometheus metrics
│   ├── db/                     # async engine + session
│   ├── models/                 # Job, Page, Link
│   ├── queue/
│   │   ├── redis.py
│   │   └── manager.py
│   ├── schemas/                # request/response models
│   ├── services/               # business logic + DB queries
│   ├── crawler/                # fetcher, parser, robots.txt
│   ├── utils/url.py
│   └── workers/crawler_worker.py
├── tests/
├── alembic/
├── docker-compose.yml
├── Dockerfile
└── requirements.txt
```

---

## Tests

```bash
# in Docker
docker compose exec web pytest -v

# locally
python -m pytest -v
```

18 tests covering API endpoints, ORM persistence, HTML parsing, URL normalization, DLQ handling, and the pending counter logic.

---

## Design notes

**Job completion tracking** — In a system where one crawl job spawns many tasks, you need a way to know when they're all done. Argus uses a Redis counter: `INCRBY` before enqueuing children, `DECR` when each task finishes. The job is marked complete only when the counter hits zero. The increment happens *before* the tasks enter the queue, so the counter never transiently drops to zero mid-crawl.

**Redis as the only middleware** — Redis handles queues, dedup, caching, rate limiting, and the pending counter. One dependency instead of three (no Celery, no RabbitMQ, no memcached). The trade-off is that the queue patterns are hand-rolled, but that's the point — it demonstrates the underlying mechanics.

**PostgreSQL full-text search** — `tsvector` + GIN is good enough for this scale and avoids adding Elasticsearch as a dependency. `ts_rank_cd` handles ranking, `ts_headline` generates snippets with highlighted matches.

---

## Config

See [.env.example](.env.example) for all available environment variables.

Key ones:

| Variable | Default | What it does |
|---|---|---|
| `DATABASE_URL` | — | Postgres connection string |
| `REDIS_URL` | — | Redis connection string |
| `CRAWL_TIMEOUT_SECONDS` | `10` | HTTP timeout for the crawler |
| `CRAWL_MAX_RETRIES` | `3` | Retry attempts with backoff |

---

## License

MIT
