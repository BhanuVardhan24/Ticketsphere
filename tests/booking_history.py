from http.cookiejar import CookieJar
from json import dumps, load
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener
from uuid import uuid4

BASE_URL = "http://127.0.0.1:8080"


class Client:
    def __init__(self):
        self.browser = build_opener(
            HTTPCookieProcessor(CookieJar())
        )

    def request(self, path, data=None, expected=200):
        headers = {}
        payload = None

        if data is not None:
            headers["Content-Type"] = "application/json"
            payload = dumps(data).encode()

        req = Request(
            BASE_URL + path,
            data=payload,
            headers=headers,
        )

        try:
            result = self.browser.open(req, timeout=15)
        except HTTPError as error:
            result = error

        with result:
            body = load(result)

            assert result.status == expected, (
                path,
                result.status,
                body,
            )

            return body

    def signup(self):
        self.request(
            "/api/signup",
            {
                "email": f"{uuid4()}@example.test",
                "display_name": "History Test",
                "password": uuid4().hex,
            },
            expected=201,
        )


def main():
    guest = Client()

    guest.request("/api/bookings", expected=401)

    print("PASS: Guest history blocked")

    user_a = Client()
    user_a.signup()

    user_b = Client()
    user_b.signup()

    history = user_a.request("/api/bookings")

    assert history["total"] == 0

    events = user_a.request("/api/events")

    event_id = None
    seat_no = None

    for event in events:
        seats = user_a.request(
            f"/api/events/{event['id']}/seats"
        )

        available = [
            seat["seat_no"]
            for seat in seats
            if seat["available"]
        ]

        if available:
            event_id = event["id"]
            seat_no = available[0]
            break

    assert event_id is not None, "No seats available"

    failed = user_a.request(
        f"/api/events/{event_id}/checkout",
        {
            "seat_no": seat_no,
            "scenario": "failed",
            "request_id": str(uuid4()),
        },
    )

    assert failed["status"] == "failed"

    confirmed = user_a.request(
        f"/api/events/{event_id}/checkout",
        {
            "seat_no": seat_no,
            "scenario": "success",
            "request_id": str(uuid4()),
        },
    )

    assert confirmed["status"] == "succeeded"

    history = user_a.request("/api/bookings")

    assert history["total"] == 2

    print("PASS: Both payment outcomes recorded")

    successful = user_a.request(
        "/api/bookings?status=confirmed"
    )

    assert successful["total"] == 1

    booking = successful["bookings"][0]

    assert booking["booking_reference"] == confirmed["booking_ref"]
    assert booking["seat_no"] == seat_no
    assert booking["created_at"] is not None

    print("PASS: Confirmed booking details")

    unsuccessful = user_a.request(
        "/api/bookings?status=failed"
    )

    assert unsuccessful["total"] == 1

    print("PASS: Failed payment history")

    other_history = user_b.request("/api/bookings")

    assert other_history["total"] == 0

    print("PASS: Account history isolation")

    user_a.request(
        "/api/bookings?page=0",
        expected=422,
    )

    user_a.request(
        "/api/bookings?status=invalid",
        expected=422,
    )

    print("PASS: Invalid history parameters rejected")

    user_a.request("/api/logout", {})

    user_a.request(
        "/api/bookings",
        expected=401,
    )

    print("PASS: Logout revokes history access")

    print("ALL BOOKING HISTORY TESTS PASSED")


if __name__ == "__main__":
    main()