# Benchmark results

Fill this in from your own runs. Nothing below has been measured yet.

Environment: <laptop CPU / RAM>, Docker Desktop, Postgres 16, Redis 7, 4 uvicorn workers, simulated payment latency 50 ms.

## 1. Search latency, cache off vs on (loadtest/bench_search.py, 2000 requests, concurrency 20)
| label | p50 ms | p95 ms | p99 ms | req/s | cache hit |
|---|---|---|---|---|---|
| no-cache | TBD | TBD | TBD | TBD | 0% |
| cache-45s | TBD | TBD | TBD | TBD | TBD |

## 2. Mixed scenario (Locust, 60 s each)
| users | endpoint | requests | failures | req/s | p50 ms | p95 ms | p99 ms |
|---|---|---|---|---|---|---|---|
| 50 | ... | TBD | | | | | |
| 100 | ... | TBD | | | | | |
| 200 | ... | TBD | | | | | |

## 3. Last-seat correctness over real HTTP
| mode | users | capacity | bookings succeeded | booked_count | result |
|---|---|---|---|---|---|
| holds | 200 | 1 | TBD | TBD | TBD |
| confirm-only | 200 | 3 | TBD | TBD | TBD |

## 4. Rate limiting
| scenario | observed |
|---|---|
| 12 rapid POST /holds, one user | TBD (expected: 10 pass, then 429 + Retry-After) |
