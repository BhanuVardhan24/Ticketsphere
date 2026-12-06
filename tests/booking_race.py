import json
import os
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from http.cookiejar import CookieJar
from threading import Barrier
from urllib.request import HTTPCookieProcessor, Request, build_opener, urlopen
from uuid import uuid4

import psycopg

BASE = "http://127.0.0.1:8080"
WORKERS = 20


def post(path, data, cookie=None):
    headers = {"Content-Type": "application/json"}
    if cookie:
        headers["Cookie"] = cookie
    return Request(BASE + path, json.dumps(data).encode(), headers=headers)


def main():
    email = f"race-{uuid4()}@example.test"
    jar = CookieJar()
    browser = build_opener(HTTPCookieProcessor(jar))
    barrier = Barrier(WORKERS)
    event_id = None

    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as db:
        try:
            with browser.open(post("/api/signup", {
                "email": email, "display_name": "Race test", "password": uuid4().hex
            }), timeout=15) as result:
                assert result.status == 201
            cookie = "; ".join(f"{c.name}={c.value}" for c in jar)
            event_id = db.execute(
                """INSERT INTO events (category,title,venue,departure,price_inr,service_date)
                   VALUES ('Movie','Race fixture','Test room','Test time',1,%s)
                   RETURNING id""", (os.getenv("SERVICE_DATE", "2026-12-12"),)
            ).fetchone()[0]
            db.execute("INSERT INTO seats VALUES (%s, 1)", (event_id,))

            def attempt(_):
                req = post(f"/api/events/{event_id}/checkout", {
                    "seat_no": 1, "scenario": "success", "request_id": str(uuid4())
                }, cookie)
                barrier.wait(timeout=15)
                with urlopen(req, timeout=30) as response:
                    return json.load(response)["status"]

            with ThreadPoolExecutor(max_workers=WORKERS) as executor:
                counts = Counter(executor.map(attempt, range(WORKERS)))
            bookings = db.execute(
                "SELECT count(*) FROM bookings WHERE event_id = %s", (event_id,)
            ).fetchone()[0]
            print(f"succeeded={counts['succeeded']} seat_taken={counts['seat_taken']} bookings={bookings}")
            assert counts == {"succeeded": 1, "seat_taken": WORKERS - 1}
            assert bookings == 1
        finally:
            with db.transaction():
                if event_id is not None:
                    db.execute("DELETE FROM payments WHERE event_id = %s", (event_id,))
                    db.execute("DELETE FROM bookings WHERE event_id = %s", (event_id,))
                    db.execute("DELETE FROM seats WHERE event_id = %s", (event_id,))
                    db.execute("DELETE FROM events WHERE id = %s", (event_id,))
                db.execute(
                    "DELETE FROM sessions WHERE account_id IN (SELECT id FROM accounts WHERE email=%s)",
                    (email,),
                )
                db.execute("DELETE FROM accounts WHERE email=%s", (email,))


if __name__ == "__main__":
    main()