import os
from uuid import uuid4

from fastapi import HTTPException


RESERVATION_SECONDS = int(
    os.getenv("RESERVATION_SECONDS", "300")
)


def payment_result(payment):
    return {
        "id": payment["id"],
        "status": payment["status"],
        "attempts": payment["attempts"],
        "booking_ref": payment["booking_ref"],
        "scenario": payment["scenario"],
        "failure_reason": payment.get("failure_reason"),
    }


def reserve_seat(conn, payment):
    event_id = payment["event_id"]
    seat_no = payment["seat_no"]

    seat = conn.execute(
        """
        SELECT seat_no
        FROM seats
        WHERE event_id = %s AND seat_no = %s
        FOR UPDATE
        """,
        (event_id, seat_no),
    ).fetchone()

    if not seat:
        raise HTTPException(404, "Seat does not exist")

    booked = conn.execute(
        """
        SELECT 1
        FROM bookings
        WHERE event_id = %s AND seat_no = %s
        """,
        (event_id, seat_no),
    ).fetchone()

    if booked:
        raise HTTPException(409, "Seat already booked")

    conn.execute(
        """
        DELETE FROM seat_reservations
        WHERE event_id = %s
          AND seat_no = %s
          AND expires_at <= clock_timestamp()
        """,
        (event_id, seat_no),
    )

    reservation = conn.execute(
        """
        INSERT INTO seat_reservations (
            event_id,
            seat_no,
            payment_id,
            expires_at
        )
        VALUES (
            %s,
            %s,
            %s,
            clock_timestamp() + make_interval(secs => %s)
        )
        ON CONFLICT DO NOTHING
        RETURNING payment_id
        """,
        (
            event_id,
            seat_no,
            payment["id"],
            RESERVATION_SECONDS,
        ),
    ).fetchone()

    if not reservation:
        raise HTTPException(
            409,
            "Seat is currently reserved by another customer",
        )


def enqueue_payment(conn, payment):
    conn.execute(
        """
        INSERT INTO payment_outbox (
            id,
            payment_id,
            attempt
        )
        VALUES (%s, %s, %s)
        ON CONFLICT (payment_id, attempt)
        DO NOTHING
        """,
        (
            uuid4(),
            payment["id"],
            payment["attempts"] + 1,
        ),
    )


def create_payment(conn, event_id, body, account, service_date):
    event = conn.execute(
        """
        SELECT 1
        FROM events
        WHERE id = %s AND service_date = %s
        """,
        (event_id, service_date),
    ).fetchone()

    if not event:
        raise HTTPException(404, "Event unavailable")

    seat = conn.execute(
        """
        SELECT 1
        FROM seats
        WHERE event_id = %s AND seat_no = %s
        """,
        (event_id, body.seat_no),
    ).fetchone()

    if not seat:
        raise HTTPException(404, "Invalid seat")

    created = conn.execute(
        """
        INSERT INTO payments (
            id,
            account_id,
            event_id,
            seat_no,
            scenario,
            status,
            async_mode
        )
        VALUES (%s, %s, %s, %s, %s, 'pending', true)
        ON CONFLICT (id) DO NOTHING
        RETURNING *
        """,
        (
            body.request_id,
            account["id"],
            event_id,
            body.seat_no,
            body.scenario,
        ),
    ).fetchone()

    if created:
        reserve_seat(conn, created)
        enqueue_payment(conn, created)

        return payment_result(created)

    existing = conn.execute(
        """
        SELECT *
        FROM payments
        WHERE id = %s
        FOR UPDATE
        """,
        (body.request_id,),
    ).fetchone()

    if (
        existing["account_id"] != account["id"]
        or existing["event_id"] != event_id
        or existing["seat_no"] != body.seat_no
        or existing["scenario"] != body.scenario
    ):
        raise HTTPException(
            409,
            "Payment ID already used with different details",
        )

    return payment_result(existing)


def retry_payment(conn, payment_id, account):
    payment = conn.execute(
        """
        SELECT *
        FROM payments
        WHERE id = %s AND account_id = %s
        FOR UPDATE
        """,
        (payment_id, account["id"]),
    ).fetchone()

    if not payment:
        raise HTTPException(404, "Payment unavailable")

    if payment["scenario"] != "retry_success":
        raise HTTPException(409, "Retry unavailable")

    if payment["status"] != "failed":
        return payment_result(payment)

    reserve_seat(conn, payment)

    payment = conn.execute(
        """
        UPDATE payments
        SET status = 'pending',
            async_mode = true,
            failure_reason = NULL
        WHERE id = %s
        RETURNING *
        """,
        (payment_id,),
    ).fetchone()

    enqueue_payment(conn, payment)

    return payment_result(payment)


def process_message(conn, payment_id, attempt):
    payment = conn.execute(
        """
        SELECT *
        FROM payments
        WHERE id = %s
        FOR UPDATE
        """,
        (payment_id,),
    ).fetchone()

    if not payment:
        raise ValueError("Unknown payment ID")

    if not payment["async_mode"]:
        raise ValueError("Unexpected synchronous payment")

    if (
        payment["status"] != "pending"
        or payment["attempts"] + 1 != attempt
    ):
        return "duplicate_ignored"

    reservation = conn.execute(
        """
        SELECT payment_id,
               expires_at > clock_timestamp() AS valid
        FROM seat_reservations
        WHERE payment_id = %s
        FOR UPDATE
        """,
        (payment_id,),
    ).fetchone()

    status = "failed"
    reason = None
    reference = None

    if not reservation or not reservation["valid"]:
        reason = "Reservation expired"

    elif payment["scenario"] == "failed":
        reason = "Simulated payment decline"

    elif (
        payment["scenario"] == "retry_success"
        and attempt == 1
    ):
        reason = "Retry required"

    else:
        account = conn.execute(
            """
            SELECT display_name
            FROM accounts
            WHERE id = %s
            """,
            (payment["account_id"],),
        ).fetchone()

        booking = conn.execute(
            """
            INSERT INTO bookings (
                reference,
                event_id,
                seat_no,
                passenger,
                account_id
            )
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (event_id, seat_no)
            DO NOTHING
            RETURNING reference
            """,
            (
                uuid4(),
                payment["event_id"],
                payment["seat_no"],
                account["display_name"],
                payment["account_id"],
            ),
        ).fetchone()

        if booking:
            conn.execute(
                """
                INSERT INTO payment_charges (
                    payment_id,
                    charge_reference
                )
                VALUES (%s, %s)
                """,
                (payment_id, uuid4()),
            )

            status = "succeeded"
            reference = booking["reference"]

        else:
            status = "seat_taken"
            reason = "Seat already booked"

    conn.execute(
        """
        UPDATE payments
        SET status = %s,
            attempts = %s,
            booking_ref = %s,
            failure_reason = %s
        WHERE id = %s
        """,
        (status, attempt, reference, reason, payment_id),
    )

    conn.execute(
        """
        DELETE FROM seat_reservations
        WHERE payment_id = %s
        """,
        (payment_id,),
    )

    return status


def expire_reservations(conn):
    expired = conn.execute(
        """
        SELECT p.id
        FROM payments p
        WHERE p.async_mode
          AND p.status = 'pending'
          AND NOT EXISTS (
              SELECT 1
              FROM seat_reservations r
              WHERE r.payment_id = p.id
                AND r.expires_at > clock_timestamp()
          )
        LIMIT 100
        FOR UPDATE OF p SKIP LOCKED
        """
    ).fetchall()

    for row in expired:
        conn.execute(
            """
            UPDATE payments
            SET status = 'failed',
                failure_reason = 'Reservation expired',
                attempts = attempts + 1
            WHERE id = %s
            """,
            (row["id"],),
        )

        conn.execute(
            """
            DELETE FROM seat_reservations
            WHERE payment_id = %s
            """,
            (row["id"],),
        )

    return len(expired)