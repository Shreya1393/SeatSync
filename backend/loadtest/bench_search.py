"""Measure GET /slots latency. Run once with SEARCH_CACHE_ENABLED=false, once with true."""
import argparse
import asyncio
import random
import statistics
import time
from collections import Counter
from datetime import date, timedelta

import httpx


async def main(a) -> None:
    async with httpx.AsyncClient(base_url=a.base_url, timeout=30) as c:
        venues = (await c.get("/venues", params={"limit": 100})).json()["items"]
        day0 = date.today() + timedelta(days=2)
        combos = [(v["id"], (day0 + timedelta(days=d)).isoformat())
                  for v in venues for d in range(5)]
        random.seed(7)
        queries = random.sample(combos, min(a.distinct, len(combos)))

        sem = asyncio.Semaphore(a.concurrency)
        latencies: list[float] = []
        cache_hdr: Counter = Counter()

        async def one(i: int) -> None:
            vid, day = queries[i % len(queries)]
            async with sem:
                t = time.perf_counter()
                r = await c.get("/slots", params={"venue_id": vid, "date": day, "limit": 50})
                latencies.append((time.perf_counter() - t) * 1000)
                assert r.status_code == 200, r.text
                cache_hdr[r.headers.get("x-cache", "?")] += 1

        for i in range(a.warmup):  # warm connections, not measured
            await one(i)
        latencies.clear()
        cache_hdr.clear()

        start = time.perf_counter()
        await asyncio.gather(*[one(i) for i in range(a.requests)])
        elapsed = time.perf_counter() - start

    q = statistics.quantiles(latencies, n=100)
    hit = cache_hdr["HIT"] / max(1, sum(cache_hdr.values()))
    row = (f"| {a.label} | {a.requests} | {a.concurrency} | {len(queries)} | "
           f"{statistics.median(latencies):.1f} | {q[94]:.1f} | {q[98]:.1f} | "
           f"{a.requests / elapsed:.0f} | {hit:.0%} |")
    print("| label | requests | concurrency | distinct queries | p50 ms | p95 ms | p99 ms | req/s | cache hit |")
    print("|---|---|---|---|---|---|---|---|---|")
    print(row)
    with open("loadtest/results.md", "a") as f:
        f.write(row + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--base-url", default="http://localhost:8000")
    p.add_argument("--label", default="run")
    p.add_argument("--requests", type=int, default=2000)
    p.add_argument("--concurrency", type=int, default=20)
    p.add_argument("--distinct", type=int, default=20)
    p.add_argument("--warmup", type=int, default=50)
    asyncio.run(main(p.parse_args()))
