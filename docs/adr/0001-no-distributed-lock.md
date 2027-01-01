# ADR 0001: no distributed lock for bookings

Status: accepted

## Context
Concurrent requests must never double-book a resource. All state lives in one
Postgres database. The first version added a Redis lock (`SET NX EX`) on top of
an EXCLUDE constraint.

## Decision
Postgres alone: `ex_booking_no_overlap` guarantees the invariant,
`FOR NO KEY UPDATE` on the resource row orders writers and guards `is_active`.

## Why not the Redis lock
Run against the original `app/core/lock.py`:

- TTL 1 s, work takes 2 s: a second request entered the critical section while
  the first was still inside it.
- Redis unreachable: `ConnectionError`, which the booking path did not handle.

From the code: release was a separate GET and DELETE, so it could delete a lock
that had passed to another owner. An atomic release or TTL renewal would narrow
these gaps, but a lease can still expire under a paused process. The database
would remain the real guarantee, so the lock adds a dependency and no safety.

## Consequences
- One less service to run, and the lock cannot outlive or undershoot the transaction.
- Requests for a busy resource wait on a row lock and hold a pool connection.

## Revisit when
- Measurements show that row-lock waits exhaust the connection pool.
- Work must be serialized outside one database (for example, calls to an
  external calendar). Then prefer idempotency keys or an outbox; if a lease is
  still needed, have the receiver check a fencing token.
