# Booking Service

![CI](https://github.com/YanaHeuer/booking-service/actions/workflows/ci.yml/badge.svg)

Pet project - a REST API for booking meeting rooms / coworking desks. Honestly the
CRUD part (rooms, users, bookings) was the boring 80% of it. The reason I actually
built this was to properly deal with the double-booking race condition instead of
hand-waving it away like most tutorial projects do.

## The actual problem

Two people hit "book" on the same room, same time slot, at basically the same
moment. If you just do the obvious thing - check if it's free, then insert - both
requests can pass the check before either one writes, and you end up with two
bookings for the same slot. Classic check-then-act race.

I ended up handling it in three layers (yes, that's a bit much for a pet project,
but I wanted to actually understand each one):

1. Redis lock on the resource_id, so a second request for the same room just waits
   its turn instead of failing outright.
2. Overlap check happens again *inside* the lock, in case something slipped through.
3. Postgres EXCLUDE constraint on the time range as the actual last resort - this
   matters because a plain `UNIQUE(resource_id, start_time)` would only catch an
   exact duplicate start time and let 10:00–11:00 and 10:30-11:30 both through.
   `tstzrange` + EXCLUDE catches any overlap, not just exact matches.

Is the third layer overkill if the lock works? Probably, most of the time. But locks
can be bypassed (misconfigured Redis, whatever), and I'd rather the DB itself refuse
to store garbage data than trust the app layer to always get it right.

`tests/integration/test_concurrent_booking.py` is the test that actually proves this
 fires two overlapping requests at once, checks that only one wins.

## Stack

FastAPI, SQLAlchemy 2.0 (async / asyncpg), Postgres, Redis, Alembic, JWT via
python-jose, pytest + pytest-asyncio. Runs via Docker Compose. CI is GitHub Actions
(`.github/workflows/ci.yml`) - ruff + pytest against real Postgres/Redis, not mocks.

## Layout

```
app/
├── api/v1/          # routers - HTTP only
├── core/            # config, JWT, the Redis lock
├── db/              # DB session setup
├── models/          # SQLAlchemy models
├── repositories/    # DB queries
├── schemas/         # Pydantic schemas
└── services/        # business logic
```

Router → service → repository, roughly. Router doesn't touch SQL, service doesn't
touch HTTP request/response objects. Makes it easier to test the actual logic
without spinning up the whole app.

## Running it

```bash
docker compose up --build
```

API on `http://localhost:8000`, docs at `/docs`.

## Tests

```bash
pip install -r requirements.txt

# one-time: the docker-compose `db` service only creates the `booking`
# database, so the test database needs to be created manually
docker compose exec db psql -U booking -d booking -c "CREATE DATABASE booking_test;"

pytest -v
```

Needs Postgres + Redis running (the `db` and `redis` services in
`docker-compose.yml`). Tests use a separate `booking_test` database, not the main one.

## Migrations

```bash
alembic revision --autogenerate -m "description"
alembic upgrade head
```