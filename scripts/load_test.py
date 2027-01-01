"""Smoke load test: python scripts/load_test.py URL EMAIL PASSWORD [requests] [concurrency]"""

import asyncio
import sys
import time

import httpx


async def main(url: str, email: str, password: str, total: int = 2000, workers: int = 50):
    async with httpx.AsyncClient(base_url=url, verify=False, timeout=30) as client:  # noqa: S501
        login = await client.post(
            "/api/v1/auth/login", data={"username": email, "password": password}
        )
        login.raise_for_status()
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        rooms = (await client.get("/api/v1/resources")).json()["items"]
        path = f"/api/v1/bookings/resource/{rooms[0]['id']}"
        latencies, statuses, queue = [], {}, iter(range(total))

        async def worker():
            for _ in queue:
                started = time.perf_counter()
                code = (await client.get(path, headers=headers)).status_code
                latencies.append(time.perf_counter() - started)
                statuses[code] = statuses.get(code, 0) + 1

        started = time.perf_counter()
        await asyncio.gather(*(worker() for _ in range(workers)))
        elapsed = time.perf_counter() - started
        latencies.sort()
        p50, p95, p99 = (latencies[int(len(latencies) * q)] * 1000 for q in (0.5, 0.95, 0.99))
        print(f"{total / elapsed:.0f} req/s, p50 {p50:.0f} ms, p95 {p95:.0f} ms, p99 {p99:.0f} ms")
        print("statuses:", statuses)


if __name__ == "__main__":
    asyncio.run(main(*sys.argv[1:4], *map(int, sys.argv[4:6])))
