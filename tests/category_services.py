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
        payload = None
        headers = {}

        if data is not None:
            payload = dumps(data).encode()

            headers["Content-Type"] = "application/json"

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


def main():
    client = Client()

    categories = {
        "movies": "Movie",
        "trains": "Train",
        "buses": "Bus",
    }

    for route in categories:
        client.request(
            f"/api/{route}/events",
            expected=401,
        )

    print("PASS: Guest catalog access blocked")

    client.request(
        "/api/signup",
        {
            "email": f"{uuid4()}@example.test",
            "password": uuid4().hex,
            "display_name": "Category Test",
        },
        expected=201,
    )

    catalogs = {}

    for route, category in categories.items():
        events = client.request(
            f"/api/{route}/events"
        )

        assert len(events) == 3

        assert all(
            event["category"] == category
            for event in events
        )

        event_id = events[0]["id"]

        seats = client.request(
            f"/api/{route}/events/{event_id}/seats"
        )

        assert len(seats) == 24

        catalogs[route] = events

        print(f"PASS: {category} catalog and seats")

    movie_id = catalogs["movies"][0]["id"]

    client.request(
        f"/api/trains/events/{movie_id}/seats",
        expected=404,
    )

    print("PASS: Cross-category seat access rejected")

    client.request(
        f"/api/buses/events/{movie_id}/checkout",
        {
            "seat_no": 1,
            "scenario": "success",
            "request_id": str(uuid4()),
        },
        expected=404,
    )

    print("PASS: Cross-category checkout rejected")

    client.request(
        "/api/unknown/events",
        expected=404,
    )

    print("PASS: Unknown category rejected")

    print("ALL CATEGORY SERVICE TESTS PASSED")


if __name__ == "__main__":
    main()