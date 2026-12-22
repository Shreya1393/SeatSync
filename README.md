# SeatSync

[![CI](https://github.com/YOUR_GITHUB_USER/seatsync/actions/workflows/ci.yml/badge.svg)](https://github.com/YOUR_GITHUB_USER/seatsync/actions/workflows/ci.yml)

A seat and room booking platform built to answer one question properly: **what happens when many people try to book the last seat at the same time?** SeatSync is a modular monolith (FastAPI, PostgreSQL, Redis, Celery) with a React frontend. Payments are simulated; everything around them (holds, idempotency, refunds, notifications) is real.

- Live demo: https://seatsync-web.onrender.com (free hosting, the first request after idle takes about a minute)
- API docs: https://seatsync-api.onrender.com/docs

## What it does

- **Browse and search** venues, rooms and time slots with filters and pagination. Results are cached in Redis with a version stamp, so any admin change invalidates every cached search at once.
- **Hold seats** for a limited time. A Redis Lua script checks and reserves capacity atomically, and an expiry sweeper cleans up stale holds.
- **Confirm a booking** with a client-supplied `Idempotency-Key`. Retrying a request, double-clicking Pay or reloading the page can never charge twice.
- **Cancel and refund** with a tiered policy: full refund 24 hours or more ahead, 50% from 2 to 24 hours, none inside 2 hours, always full when an admin cancels.
- **Get notified**: booking events are written to an outbox table in the same transaction as the booking, then delivered by Celery as emails and as HMAC-signed webhooks with exponential backoff.
- **Operate it**: an admin dashboard shows occupancy, revenue and cancellations, grouped by venue or day.
- **Stay safe under load**: per-user token-bucket rate limiting on holds and bookings, JWT access tokens with rotating refresh tokens and reuse detection, argon2 password hashing, and role-based access control.

## Architecture

```mermaid
flowchart LR
  U["Browser<br/>React + Vite SPA"] -->|REST + JWT| API["FastAPI API<br/>modular monolith"]
  API --> PG[("PostgreSQL<br/>source of truth")]
  API --> R[("Redis<br/>holds, search cache,<br/>rate limits, token denylist")]
  API -. "outbox row, same transaction" .-> PG
  BEAT["Celery beat"] --> W["Celery worker"]
  W --> PG
  W --> R
  W --> MAIL["Email<br/>console or SMTP"]
  W --> HOOK["Customer webhooks<br/>HMAC signed"]
```

### Booking flow

```mermaid
sequenceDiagram
  participant C as Client
  participant A as API
  participant R as Redis
  participant D as PostgreSQL
  participant P as Payment gateway (simulated)
  C->>A: POST /holds
  A->>R: Lua script: reserve if held + qty fits
  A->>D: insert hold row
  A-->>C: 201 hold with expires_at
  C->>A: POST /bookings + Idempotency-Key
  A->>D: SELECT hold FOR UPDATE, replay if key already used
  A->>P: charge (retries, idempotent)
  A->>D: UPDATE slot SET booked = booked + qty WHERE booked + qty <= capacity
  alt capacity already gone
    A->>P: refund (compensation)
    A-->>C: 409 sold_out
  else claimed
    A->>D: insert booking, payment, outbox event, COMMIT
    A->>R: release hold
    A-->>C: 201 booking
  end
```

## How correctness is guaranteed

| Problem | Mechanism | Verified by |
|---|---|---|
| Overbooking the last seat | One atomic `UPDATE ... WHERE booked_count + qty <= capacity` on the slot row; Redis holds are only a soft reservation | `test_booking_concurrency.py`, plus `loadtest/last_seat.py` (200 real HTTP clients, 4 workers) |
| Double charge on retry | Per-user idempotency key, request hash check, row lock on the hold | `test_bookings_api.py`, `test_booking_concurrency.py` |
| Charge succeeded but seat is gone | Compensating refund | `test_bookings_api.py` |
| Lost notification after a crash | Outbox row written in the booking transaction, dispatched by a poller | `test_outbox_*.py` |
| Webhook forgery and SSRF | HMAC-SHA256 over timestamp and body, private addresses rejected, redirects not followed | `test_webhook_*.py` |
| Stolen refresh token | Rotation with reuse detection that revokes the whole token family | `test_auth_api.py` |
| Abuse of hot endpoints | Atomic Lua token bucket per user, 50 parallel requests allow exactly the burst | `test_rate_limiter.py`, `test_rate_limit_api.py` |
| Schema drift | Alembic migrations tested through upgrade, downgrade and upgrade again | `test_migrations.py` |

Redis is an optimisation, not the authority. If it loses every hold, the database claim at confirmation still prevents overbooking.

## Tech stack

| Layer | Choice |
|---|---|
| API | Python 3.11, FastAPI, SQLAlchemy 2 (async), Alembic, Pydantic v2 |
| Data | PostgreSQL 16 (GiST exclusion constraint stops overlapping slots in a room), Redis 7 |
| Background | Celery with beat, transactional outbox |
| Frontend | React 18, Vite, TypeScript, React Router, TanStack Query |
| Quality | pytest (200+ tests), Vitest and Testing Library (50+ tests), ruff, GitHub Actions |
| Delivery | Docker Compose for dev and production-like runs, nginx, Render Blueprint |

## Run it locally

```bash
cp .env.example .env
docker compose up --build -d
docker compose exec api alembic upgrade head
docker compose exec api python -m app.seed
docker compose exec api python -m app.cli --email admin@example.com --password 'ChangeMe-12345'
docker compose up -d frontend        # http://localhost:5173, API docs at http://localhost:8000/docs
```

Tests:

```bash
docker compose exec api pytest -v
docker compose exec frontend npm test
```

A production-like stack (immutable images, nginx proxy, one-shot migration service) runs with `make prod-up` after copying `.env.prod.example` to `.env.prod`.

## Performance

Measured on <your machine>, 4 uvicorn workers, simulated 50 ms payment latency. Raw numbers are in [`backend/loadtest/RESULTS.md`](backend/loadtest/RESULTS.md).

| Scenario | Result |
|---|---|
| Search p95, cache off | TBD |
| Search p95, cache on | TBD |
| Mixed Locust load, 100 users | TBD requests/s, p95 TBD |
| 200 clients race for 1 seat | TBD (run `loadtest/last_seat.py`; the pass condition is exactly 1 booking and `booked_count` = 1) |

## Deployment

A Render Blueprint ([`render.yaml`](render.yaml)) provisions the API, a static frontend, Postgres and Key Value. The free tier needs compromises, documented in [`docs/deploy-render.md`](docs/deploy-render.md): the Celery worker and beat run inside the API container, migrations run at start-up, and the free database expires after 30 days.

## Trade-offs and known limits

- **Modular monolith, not microservices.** One deployable and one transaction boundary keep the booking path simple and consistent. Module boundaries (`services/`, `api/`) leave room to split later.
- **Charge before claim.** The seat claim is the last step before commit, so a lost race means a refund. The alternative, claiming first and charging inside the transaction, would hold a row lock across a network call.
- **At-least-once delivery.** The outbox guarantees events are not lost, not that they are delivered once. Receivers should deduplicate.
- **Redis is a hard dependency for authenticated requests** because the access-token denylist lives there. The rate limiter and search cache fail open.
- **Refresh token in `localStorage`.** Simple, but readable by any XSS. A production hardening step is an `httpOnly` cookie with CSRF protection.
- **Hold countdown uses the browser clock.** The server stays the authority on expiry.
- **Single currency in the dashboard** (INR), and payments and refunds are simulated.

## Project layout

```
backend/    FastAPI app (api, services, models, cache, worker), migrations, tests, loadtest
frontend/   React app, nginx config, Dockerfile
docs/       Deployment guide
render.yaml Render Blueprint
docker-compose.yml, docker-compose.prod.yml
.github/    CI, keep-warm, Dependabot
```
