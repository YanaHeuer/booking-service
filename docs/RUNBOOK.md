# Runbook (single Linux server)

`dc` below means `docker compose -f compose.prod.yml`.

## First deploy
1. Point a DNS record at the server; open ports 80 and 443 only (plus SSH).
2. `cp .env.example .env`, set `SECRET_KEY`, `DOMAIN`, `POSTGRES_PASSWORD`; `chmod 600 .env`.
3. `dc up -d --build`
4. `dc run --rm api python -m app.cli create-admin you@example.com`
5. Check `https://$DOMAIN/health`.

## Release and rollback
Release: `git pull`, `dc run --rm backup once`, then `VERSION=<git sha> dc up -d --build`.
Rollback: `VERSION=<previous sha> dc up -d --no-build api`. Migrations are not
rolled back automatically, so keep them backward compatible with the previous release.
A release restarts the single API container: expect a few seconds of downtime.

## Backups
Daily to `./backups`, kept 14 days. **Copy them off this server** (not set up here).
Restore:

    dc stop api backup
    dc run --rm --entrypoint sh backup /scripts/restore.sh /backups/<file>.dump
    dc up -d

Rehearse a restore before you need one.

## Incidents
| Symptom | Look at |
|---|---|
| 503 responses | `dc logs api` for `database_unavailable`; is `db` healthy? long locks? |
| 500 responses | search logs for the `request_id` from the response |
| 429 for real users | many users behind one IP; limits are in `app/api/v1/auth.py` |
| Compromised account | `dc run --rm api python -m app.cli disable-user EMAIL` |
| Leaked `SECRET_KEY` | change it, `dc up -d`, then revoke sessions (below) |

Revoke all sessions:
`dc exec db psql -U booking -c "UPDATE refresh_tokens SET revoked_at = now()"`

## Monitoring (to be connected)
`api:8000/metrics` is reachable inside the compose network only. Alert on: 5xx rate,
p95 latency, `/health` from outside, disk space, `BACKUP FAILED` in logs.
