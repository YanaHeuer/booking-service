# Booking Service

![CI](https://github.com/YanaHeuer/booking-service/actions/workflows/ci.yml/badge.svg)

REST API for booking meeting rooms and coworking desks. The interesting part is
not double-booking a slot when requests arrive at the same moment.

## How double-booking is prevented

- **Invariant:** the Postgres `EXCLUDE` constraint `ex_booking_no_overlap` rejects
  overlapping active bookings of a resource, whatever code path writes them.
  Intervals are half-open, so 10:00-11:00 and 11:00-12:00 don't conflict.
- **Ordering:** booking locks the resource row (`FOR NO KEY UPDATE`) until commit.
  Writers for one room queue up, and deactivation can't slip in between the
  "is it active?" check and the insert.

There is deliberately no Redis lock: a TTL lock can expire while its owner is still
working, and the database already provides both guarantees in one transaction.
Details: [ADR 0001](docs/adr/0001-no-distributed-lock.md).

## Run

```bash
cp .env.example .env      # set SECRET_KEY
docker compose up --build # migrations run automatically
docker compose run --rm api python -m app.cli create-admin you@example.com
```

API: http://localhost:8000, docs: `/docs`, probes: `/health`, `/health/ready`.
This compose file is for development. For a server see [docs/RUNBOOK.md](docs/RUNBOOK.md).

## Develop

```bash
pip install -r requirements-dev.txt
docker compose up -d db   # .env with SECRET_KEY is required here too
pytest                    # creates booking_test if missing
ruff check . && ruff format --check .
alembic revision --autogenerate -m "description"
```

## Layout

`api` (HTTP) → `services` (rules, transactions) → `repositories` (queries).
Services raise domain errors from `core/errors.py`; `main.py` maps them to HTTP.

## Known limits

- No email verification or password reset (needs a mail provider).
- Logout revokes the refresh token; the access token lives up to 15 more minutes.
  Disabling a user takes effect immediately.
- `capacity` is descriptive: a booking takes the whole resource.
