import hashlib
import hmac
import json
import os
import re
import secrets
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID, uuid4

from async_payments import create_payment, payment_result, retry_payment
from booking_services import (
    SERVICE_DISABLED,
    SERVICE_MODE,
    checkout_event,
    get_catalog,
    get_seat_map,
    validate_service,
)
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from instrumentation import install_metrics
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, Field
from redis import Redis
from redis.exceptions import RedisError

STATIC = Path(__file__).parent / "static"
SERVICE_DATE = date.fromisoformat(os.getenv("SERVICE_DATE", "2026-12-12"))
ASYNC_PAYMENTS = os.getenv("ASYNC_PAYMENTS", "false").lower() == "true"
CATALOG_KEY = f"ticketsphere:catalog:v2:{SERVICE_DATE}"
COOKIE = "ts_session"
SESSION_SECONDS = 8 * 60 * 60
SECURE_COOKIE = os.getenv("COOKIE_SECURE", "false").lower() == "true"


@asynccontextmanager
async def lifespan(app: FastAPI):
    db = ConnectionPool(
        os.environ["DATABASE_URL"],
        min_size=1,
        max_size=int(os.getenv("DB_POOL_MAX", "4")),
        timeout=4,
        kwargs={"row_factory": dict_row, "connect_timeout": 3},
        open=False,
    )
    cache = Redis.from_url(
        os.environ["REDIS_URL"],
        decode_responses=True,
        socket_timeout=0.4,
        socket_connect_timeout=0.4,
    )
    db.open()
    app.state.db = db
    app.state.cache = cache
    try:
        yield
    finally:
        cache.close()
        db.close()


app = FastAPI(title="TicketSphere", lifespan=lifespan)
install_metrics(app, pool_getter=lambda: getattr(app.state, "db", None))
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class Registration(Credentials):
    display_name: str = Field(min_length=1, max_length=80)


class Checkout(BaseModel):
    seat_no: int = Field(gt=0)
    scenario: Literal["success", "failed", "retry_success"]
    request_id: UUID


def password_digest(password, salt):
    return hashlib.scrypt(
        password.encode(), salt=salt, n=2**15, r=8, p=1,
        maxmem=64 * 1024 * 1024, dklen=32,
    )


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def start_session(conn, response, account_id):
    token = secrets.token_urlsafe(32)
    conn.execute(
        """INSERT INTO sessions VALUES
           (%s, %s, now() + interval '8 hours')""",
        (token_hash(token), account_id),
    )
    response.set_cookie(
        COOKIE, token, httponly=True, secure=SECURE_COOKIE,
        samesite="lax", max_age=SESSION_SECONDS, path="/",
    )


def current_account(request: Request):
    token = request.cookies.get(COOKIE, "")
    if token:
        with app.state.db.connection() as conn:
            row = conn.execute(
                """SELECT a.id, a.display_name FROM sessions s
                   JOIN accounts a ON a.id = s.account_id
                   WHERE s.token_hash = %s AND s.expires_at > now()""",
                (token_hash(token),),
            ).fetchone()
            if row:
                return row
    raise HTTPException(401, "Please sign in")

CurrentAccount = Annotated[dict, Depends(current_account)]

@app.get("/")
def home():
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-store"})


@app.get("/book")
def booking_page(request: Request):
    try:
        current_account(request)
    except HTTPException:
        return RedirectResponse("/", status_code=303)
    return FileResponse(STATIC / "booking.html", headers={"Cache-Control": "no-store"})


@app.get("/healthz")
def health():
    return {
        "status": "alive",
        "service": SERVICE_MODE,
        "version": os.getenv("APP_VERSION", "local"),
    }


@app.get("/readyz")
def ready():
    try:
        with app.state.db.connection() as conn:
            conn.execute(
                """SELECT e.service_date, p.booking_ref, a.password_hash, s.token_hash
                   FROM events e, payments p, accounts a, sessions s LIMIT 0"""
            )
    except Exception as exc:
        raise HTTPException(503, "Booking database unavailable") from exc
    return {"status": "ready"}


@app.post("/api/signup", status_code=201)
def signup(body: Registration, response: Response):
    email = body.email.strip().lower()
    name = body.display_name.strip()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise HTTPException(422, "Enter a valid email address")
    if not name or len(body.password) < 10:
        raise HTTPException(422, "Enter a name and a password of at least 10 characters")
    salt = secrets.token_bytes(16)
    stored = f"{salt.hex()}:{password_digest(body.password, salt).hex()}"
    with app.state.db.connection() as conn:
        user = conn.execute(
            """INSERT INTO accounts (email, display_name, password_hash)
               VALUES (%s, %s, %s) ON CONFLICT (email) DO NOTHING RETURNING id""",
            (email, name, stored),
        ).fetchone()
        if not user:
            raise HTTPException(409, "An account already exists for this email")
        start_session(conn, response, user["id"])
    return {"display_name": name}


@app.post("/api/login")
def login(body: Credentials, response: Response):
    with app.state.db.connection() as conn:
        user = conn.execute(
            "SELECT * FROM accounts WHERE email = %s", (body.email.strip().lower(),)
        ).fetchone()
        stored = user["password_hash"] if user else "00" * 16 + ":" + "00" * 32
        salt, expected = stored.split(":")
        matches = hmac.compare_digest(
            password_digest(body.password, bytes.fromhex(salt)).hex(), expected
        )
        if not user or not matches:
            raise HTTPException(401, "Incorrect email or password")
        start_session(conn, response, user["id"])
    return {"display_name": user["display_name"]}


@app.post("/api/logout")
def logout(request: Request, response: Response):
    with app.state.db.connection() as conn:
        conn.execute(
            "DELETE FROM sessions WHERE token_hash = %s",
            (token_hash(request.cookies.get(COOKIE, "")),),
        )
    response.delete_cookie(COOKIE, path="/")
    return {"signed_out": True}


@app.get("/api/me")
def me(account: CurrentAccount):
    return {"display_name": account["display_name"]}


@app.get("/api/events")
def events(response: Response, account: CurrentAccount):
    response.headers["Cache-Control"] = "private, no-store"
    cache_status = "MISS"
    try:
        cached = app.state.cache.get(CATALOG_KEY)
        if cached is not None:
            result = json.loads(cached)
            response.headers["X-Cache"] = "HIT"
            return result
    except (ValueError, RedisError):
        cache_status = "BYPASS"

    with app.state.db.connection() as conn:
        rows = conn.execute(
            """SELECT id, category, title, venue, departure, price_inr,
                      service_date::text AS service_date
               FROM events WHERE service_date = %s ORDER BY category, id""",
            (SERVICE_DATE,),
        ).fetchall()
    if cache_status == "MISS":
        try:
            app.state.cache.setex(CATALOG_KEY, 60, json.dumps(rows))
        except RedisError:
            cache_status = "BYPASS"
    response.headers["X-Cache"] = cache_status
    return rows


@app.get("/api/events/{event_id}/seats")
def seats(
    event_id: int,
    response: Response,
    account: CurrentAccount,
):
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
            WHERE s.event_id = %s
              AND e.service_date = %s
            ORDER BY s.seat_no
            """,
            (event_id, SERVICE_DATE),
        ).fetchall()
    if not rows:
        raise HTTPException(404, "Seat map unavailable")
    return rows


def process_payment(conn, payment, account):
    """Caller holds the payment row lock until the transaction commits."""
    attempts = payment["attempts"] + 1
    reference = None
    status = "failed"
    should_succeed = payment["scenario"] == "success" or (
        payment["scenario"] == "retry_success" and attempts >= 2
    )
    if should_succeed:
        booking = conn.execute(
            """INSERT INTO bookings (reference, event_id, seat_no, passenger, account_id)
               VALUES (%s, %s, %s, %s, %s)
               ON CONFLICT (event_id, seat_no) DO NOTHING RETURNING reference""",
            (uuid4(), payment["event_id"], payment["seat_no"],
             account["display_name"], account["id"]),
        ).fetchone()
        if booking:
            reference = booking["reference"]
            status = "succeeded"
        else:
            status = "seat_taken"
    return conn.execute(
        """UPDATE payments SET attempts = %s, status = %s, booking_ref = %s
           WHERE id = %s RETURNING id, status, attempts, booking_ref, scenario""",
        (attempts, status, reference, payment["id"]),
    ).fetchone()


@app.post("/api/events/{event_id}/checkout")
def checkout(
    event_id: int,
    body: Checkout,
    response: Response,
    account: CurrentAccount,
):
    if ASYNC_PAYMENTS:
        with app.state.db.connection() as conn:
            result = create_payment(
                conn,
                event_id,
                body,
                account,
                SERVICE_DATE,
            )
        if result["status"] == "pending":
            response.status_code = 202
        return result

    with app.state.db.connection() as conn:
        seat = conn.execute(
            """SELECT 1 FROM seats s JOIN events e ON e.id = s.event_id
               WHERE s.event_id = %s AND s.seat_no = %s AND e.service_date = %s""",
            (event_id, body.seat_no, SERVICE_DATE),
        ).fetchone()
        if not seat:
            raise HTTPException(404, "Seat unavailable for this date")
        conn.execute(
            """INSERT INTO payments (id, account_id, event_id, seat_no, scenario, status)
               VALUES (%s, %s, %s, %s, %s, 'pending') ON CONFLICT (id) DO NOTHING""",
            (body.request_id, account["id"], event_id, body.seat_no, body.scenario),
        )
        payment = conn.execute(
            "SELECT * FROM payments WHERE id = %s FOR UPDATE", (body.request_id,)
        ).fetchone()
        if (payment["account_id"], payment["event_id"], payment["seat_no"], payment["scenario"]) != (
            account["id"], event_id, body.seat_no, body.scenario
        ):
            raise HTTPException(409, "Checkout ID already used")
        if payment["status"] == "pending":
            return process_payment(conn, payment, account)
        return {k: payment[k] for k in ("id", "status", "attempts", "booking_ref", "scenario")}


@app.post("/api/payments/{payment_id}/retry")
def retry(
    payment_id: UUID,
    response: Response,
    account: CurrentAccount,
):
    if ASYNC_PAYMENTS:
        with app.state.db.connection() as conn:
            result = retry_payment(
                conn,
                payment_id,
                account,
            )
        if result["status"] == "pending":
            response.status_code = 202
        return result

    with app.state.db.connection() as conn:
        payment = conn.execute(
            """SELECT * FROM payments WHERE id = %s AND account_id = %s FOR UPDATE""",
            (payment_id, account["id"]),
        ).fetchone()
        if not payment:
            raise HTTPException(404, "Payment unavailable")
        if payment["scenario"] != "retry_success":
            raise HTTPException(409, "This simulation does not support retry")
        if payment["status"] == "failed":
            return process_payment(conn, payment, account)
        return {k: payment[k] for k in ("id", "status", "attempts", "booking_ref", "scenario")}

@app.get("/api/bookings")
def booking_history(
    response: Response,
    account: CurrentAccount,
    page: int = 1,
    status: Literal[
        "all",
        "confirmed",
        "failed",
        "pending",
    ] = "all",
):
    response.headers["Cache-Control"] = "private, no-store"

    page_size = 10
    offset = (page - 1) * page_size

    if page < 1 or page > 100000:
        raise HTTPException(422, "Invalid page number")

    filters = {
        "all": None,
        "confirmed": ["succeeded"],
        "failed": ["failed", "seat_taken"],
        "pending": ["pending"],
    }

    selected_statuses = filters[status]

    where_clause = "p.account_id = %s"

    parameters = [account["id"]]

    if selected_statuses:
        where_clause += " AND p.status = ANY(%s)"
        parameters.append(selected_statuses)

    with app.state.db.connection() as conn:
        total = conn.execute(
            f"""
            SELECT COUNT(*) AS total
            FROM payments p
            WHERE {where_clause}
            """,
            parameters,
        ).fetchone()["total"]

        records = conn.execute(
            f"""
            SELECT
                p.id AS payment_id,
                p.booking_ref AS booking_reference,
                p.status AS payment_status,
                p.attempts,
                p.seat_no,
                p.created_at,
                p.updated_at,

                e.id AS event_id,
                e.category,
                e.title,
                e.venue,
                e.departure,
                e.price_inr,
                e.service_date,

                b.created_at AS booked_at,

                CASE
                    WHEN p.status = 'succeeded'
                        THEN 'confirmed'
                    WHEN p.status = 'pending'
                        THEN 'pending'
                    ELSE 'failed'
                END AS booking_status

            FROM payments p

            JOIN events e
              ON e.id = p.event_id

            LEFT JOIN bookings b
              ON b.reference = p.booking_ref
              AND b.account_id = p.account_id

            WHERE {where_clause}

            ORDER BY
                p.created_at DESC NULLS LAST,
                p.id DESC

            LIMIT %s OFFSET %s
            """,
            [*parameters, page_size, offset],
        ).fetchall()

    return {
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": (total + page_size - 1) // page_size,
        "bookings": records,
    }


@app.get("/api/payments/{payment_id}")
def get_payment_status(
    payment_id: UUID,
    response: Response,
    account: CurrentAccount,
):
    response.headers["Cache-Control"] = "private, no-store"
    with app.state.db.connection() as conn:
        payment = conn.execute(
            """
            SELECT *
            FROM payments
            WHERE id = %s AND account_id = %s
            """,
            (payment_id, account["id"]),
        ).fetchone()
    if not payment:
        raise HTTPException(404, "Payment unavailable")
    return payment_result(payment)

@app.get("/version")
def version():
    return {
        "application": "ticketsphere",
        "version": os.getenv("APP_VERSION", "local"),
        "service": SERVICE_MODE,
        "environment": os.getenv("ENVIRONMENT", "local"),
        "async_payments": ASYNC_PAYMENTS,
        "service_disabled": SERVICE_DISABLED,
    }

@app.get("/api/{category}/events")
def category_events(
    category: str,
    response: Response,
    account: CurrentAccount,
):
    return get_catalog(
        app,
        category,
        SERVICE_DATE,
        response,
    )


@app.get("/api/{category}/events/{event_id}/seats")
def category_seats(
    category: str,
    event_id: int,
    response: Response,
    account: CurrentAccount,
):
    return get_seat_map(
        app,
        category,
        event_id,
        SERVICE_DATE,
        response,
    )


@app.post("/api/{category}/events/{event_id}/checkout")
def category_checkout(
    category: str,
    event_id: int,
    body: Checkout,
    response: Response,
    account: CurrentAccount,
):
    if not ASYNC_PAYMENTS:
        validate_service(category)

        category_name = {
            "movies": "Movie",
            "trains": "Train",
            "buses": "Bus",
        }[category]

        with app.state.db.connection() as conn:
            event = conn.execute(
                """
                SELECT id
                FROM events
                WHERE id = %s
                  AND category = %s
                  AND service_date = %s
                """,
                (event_id, category_name, SERVICE_DATE),
            ).fetchone()

        if not event:
            raise HTTPException(
                status_code=404,
                detail="Event unavailable for this category",
            )

        return checkout(
            event_id,
            body,
            response,
            account,
        )

    return checkout_event(
        app,
        category,
        event_id,
        body,
        account,
        SERVICE_DATE,
        response,
    )


@app.get("/api/{category}/version")
def category_version(category: str):
    validate_service(category)

    return {
        "service": SERVICE_MODE,
        "category": category,
        "version": os.getenv("APP_VERSION", "local"),
        "environment": os.getenv("ENVIRONMENT", "local"),
    }