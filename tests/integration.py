import json
from http.cookiejar import CookieJar
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener
from uuid import uuid4

BASE_URL = "http://127.0.0.1:8080"

cookies = CookieJar()
browser = build_opener(HTTPCookieProcessor(cookies))


def request(path, data=None, expected=200):
    headers = {}

    payload = None

    if data is not None:
        headers["Content-Type"] = "application/json"
        payload = json.dumps(data).encode()

    req = Request(
        BASE_URL + path,
        data=payload,
        headers=headers,
    )

    try:
        response = browser.open(req, timeout=15)
    except HTTPError as error:
        response = error

    with response:
        body = json.load(response)

        assert response.status == expected, (
            path,
            response.status,
            body,
        )

        return body, response.headers


def main():
    email = f"ci-{uuid4()}@example.test"
    password = uuid4().hex

    request("/healthz")
    request("/readyz")

    print("PASS: Health and readiness")

    request("/api/events", expected=401)

    print("PASS: Guest access blocked")

    request(
        "/api/signup",
        {
            "email": email,
            "password": password,
            "display_name": "CI Test User",
        },
        expected=201,
    )

    print("PASS: Account registration")

    request("/api/logout", {})

    request(
        "/api/login",
        {
            "email": email,
            "password": "incorrect-password",
        },
        expected=401,
    )

    print("PASS: Invalid login rejected")

    request(
        "/api/login",
        {
            "email": email,
            "password": password,
        },
    )

    print("PASS: Valid login")

    events, _ = request("/api/events")

    assert len(events) == 9

    for category in ["Movie", "Bus", "Train"]:
        count = sum(
            event["category"] == category
            for event in events
        )

        assert count == 3

    assert len({event["service_date"] for event in events}) == 1

    print("PASS: Nine listings and one booking date")

    _, headers = request("/api/events")

    assert headers.get("X-Cache") == "HIT"

    print("PASS: Redis cache hit")

    event_id = events[0]["id"]

    seats, _ = request(f"/api/events/{event_id}/seats")

    available = [
        seat["seat_no"]
        for seat in seats
        if seat["available"]
    ]

    assert len(available) >= 2

    first_seat = available[0]
    second_seat = available[1]

    failed, _ = request(
        f"/api/events/{event_id}/checkout",
        {
            "seat_no": first_seat,
            "scenario": "failed",
            "request_id": str(uuid4()),
        },
    )

    assert failed["status"] == "failed"
    assert failed["booking_ref"] is None

    print("PASS: Failed payment")

    retry_payment, _ = request(
        f"/api/events/{event_id}/checkout",
        {
            "seat_no": first_seat,
            "scenario": "retry_success",
            "request_id": str(uuid4()),
        },
    )

    assert retry_payment["status"] == "failed"

    retry_result, _ = request(
        f"/api/payments/{retry_payment['id']}/retry",
        {},
    )

    assert retry_result["status"] == "succeeded"
    assert retry_result["attempts"] == 2

    print("PASS: Payment retry successful")

    duplicate_retry, _ = request(
        f"/api/payments/{retry_payment['id']}/retry",
        {},
    )

    assert duplicate_retry["booking_ref"] == retry_result["booking_ref"]
    assert duplicate_retry["attempts"] == 2

    print("PASS: Duplicate payment retry is idempotent")

    request_id = str(uuid4())

    checkout = {
        "seat_no": second_seat,
        "scenario": "success",
        "request_id": request_id,
    }

    payment, _ = request(
        f"/api/events/{event_id}/checkout",
        checkout,
    )

    assert payment["status"] == "succeeded"

    duplicate, _ = request(
        f"/api/events/{event_id}/checkout",
        checkout,
    )

    assert payment["booking_ref"] == duplicate["booking_ref"]

    print("PASS: Checkout idempotency")

    conflict, _ = request(
        f"/api/events/{event_id}/checkout",
        {
            "seat_no": second_seat,
            "scenario": "success",
            "request_id": str(uuid4()),
        },
    )

    assert conflict["status"] == "seat_taken"

    print("PASS: Duplicate seat booking prevented")

    request("/api/logout", {})

    request("/api/events", expected=401)

    print("PASS: Logout and session invalidation")

    print("ALL INTEGRATION TESTS PASSED")


if __name__ == "__main__":
    main()