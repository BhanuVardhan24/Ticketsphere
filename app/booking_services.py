import json
import os

from async_payments import create_payment
from fastapi import HTTPException, Response
from redis.exceptions import RedisError

SERVICE_MODE = os.getenv(
    "SERVICE_MODE",
    "all",
).lower()

SERVICE_DISABLED = (
    os.getenv("SERVICE_DISABLED", "false").lower()
    == "true"
)

CATEGORIES = {
    "movies": "Movie",
    "trains": "Train",
    "buses": "Bus",
}


def validate_service(category):
    if category not in CATEGORIES:
        raise HTTPException(
            status_code=404,
            detail="Unknown booking category",
        )

    expected_mode = CATEGORIES[category].lower()

    if SERVICE_MODE not in ("all", expected_mode):
        raise HTTPException(
            status_code=404,
            detail="Service does not handle this category",
        )

    if SERVICE_DISABLED:
        raise HTTPException(
            status_code=503,
            detail=f"{CATEGORIES[category]} service unavailable",
        )

    return CATEGORIES[category]


def get_catalog(app, category, service_date, response: Response):
    category_name = validate_service(category)

    cache_key = (
        f"ticketsphere:catalog:v3:"
        f"{service_date}:{category}"
    )

    response.headers["Cache-Control"] = "private, no-store"

    cache_status = "MISS"

    try:
        cached = app.state.cache.get(cache_key)

        if cached is not None:
            data = json.loads(cached)

            response.headers["X-Cache"] = "HIT"

            return data

    except (RedisError, ValueError):
        cache_status = "BYPASS"

    with app.state.db.connection() as conn:
        events = conn.execute(
            """
            SELECT
                id,
                category,
                title,
                venue,
                departure,
                price_inr,
                service_date::text AS service_date
            FROM events
            WHERE category = %s
              AND service_date = %s
            ORDER BY id
            """,
            (category_name, service_date),
        ).fetchall()

    if cache_status == "MISS":
        try:
            app.state.cache.setex(
                cache_key,
                60,
                json.dumps(events),
            )

        except RedisError:
            cache_status = "BYPASS"

    response.headers["X-Cache"] = cache_status

    return events


def get_seat_map(
    app,
    category,
    event_id,
    service_date,
    response,
):
    category_name = validate_service(category)

    response.headers["Cache-Control"] = "private, no-store"

    with app.state.db.connection() as conn:
        rows = conn.execute(
            """
            SELECT
                s.seat_no,

                (
                    b.reference IS NULL
                    AND r.payment_id IS NULL
                ) AS available

            FROM seats s

            JOIN events e
              ON e.id = s.event_id

            LEFT JOIN bookings b
              ON b.event_id = s.event_id
              AND b.seat_no = s.seat_no

            LEFT JOIN seat_reservations r
              ON r.event_id = s.event_id
              AND r.seat_no = s.seat_no
              AND r.expires_at > clock_timestamp()

            WHERE e.id = %s
              AND e.category = %s
              AND e.service_date = %s

            ORDER BY s.seat_no
            """,
            (
                event_id,
                category_name,
                service_date,
            ),
        ).fetchall()

    if not rows:
        raise HTTPException(
            status_code=404,
            detail="Event unavailable for this category",
        )

    return rows


def checkout_event(
    app,
    category,
    event_id,
    body,
    account,
    service_date,
    response,
):
    category_name = validate_service(category)

    with app.state.db.connection() as conn:
        event = conn.execute(
            """
            SELECT id
            FROM events
            WHERE id = %s
              AND category = %s
              AND service_date = %s
            """,
            (
                event_id,
                category_name,
                service_date,
            ),
        ).fetchone()

        if not event:
            raise HTTPException(
                status_code=404,
                detail="Event unavailable for this category",
            )

        result = create_payment(
            conn,
            event_id,
            body,
            account,
            service_date,
        )

    if result["status"] == "pending":
        response.status_code = 202

    return result