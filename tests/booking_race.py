import json
import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import psycopg

URL = "http://127.0.0.1:8080"
WORKERS = 20


def main():
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as db:
        event_id = db.execute(
            """INSERT INTO events (category, title, venue, departure, price_inr)
               VALUES ('Movie', 'Concurrency test', 'Test room', 'Test time', 1)
               RETURNING id"""
        ).fetchone()[0]
        try:
            db.execute("INSERT INTO seats VALUES (%s, 1)", (event_id,))
            barrier = Barrier(WORKERS)

            def attempt(number):
                data = json.dumps({"seat_no": 1, "passenger": f"Tester {number}"}).encode()
                request = Request(
                    f"{URL}/api/events/{event_id}/bookings",
                    data=data,
                    headers={"Content-Type": "application/json"},
                )
                barrier.wait(timeout=10)
                try:
                    with urlopen(request, timeout=20) as response:
                        return response.status
                except HTTPError as exc:
                    return exc.code

            with ThreadPoolExecutor(max_workers=WORKERS) as executor:
                statuses = list(executor.map(attempt, range(WORKERS)))

            count = db.execute(
                "SELECT count(*) FROM bookings WHERE event_id = %s", (event_id,)
            ).fetchone()[0]
            print(f"201={statuses.count(201)} 409={statuses.count(409)} DB bookings={count}")
            assert statuses.count(201) == 1, statuses
            assert statuses.count(409) == WORKERS - 1, statuses
            assert count == 1, count
        finally:
            db.execute("DELETE FROM bookings WHERE event_id = %s", (event_id,))
            db.execute("DELETE FROM seats WHERE event_id = %s", (event_id,))
            db.execute("DELETE FROM events WHERE id = %s", (event_id,))


if __name__ == "__main__":
    main()
