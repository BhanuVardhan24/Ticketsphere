import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, Field, field_validator
from redis import Redis
from redis.exceptions import RedisError

STATIC = Path(__file__).parent / "static"
CATALOG_KEY = "ticketsphere:v1:catalog"


@asynccontextmanager
async def lifespan(app: FastAPI):
    pool = ConnectionPool(
        os.environ["DATABASE_URL"],
        min_size=1,
        max_size=8,
        timeout=4,
        kwargs={"row_factory": dict_row, "connect_timeout": 3},
        open=False,
    )
    cache = Redis.from_url(
        os.environ["REDIS_URL"],
        decode_responses=True,
        socket_connect_timeout=0.4,
        socket_timeout=0.4,
        retry_on_timeout=False,
    )
    pool.open()
    app.state.db = pool
    app.state.cache = cache
    try:
        yield
    finally:
        cache.close()
        pool.close()


app = FastAPI(title="TicketSphere", version="1.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class BookingRequest(BaseModel):
    seat_no: int = Field(gt=0)
    passenger: str = Field(min_length=1, max_length=80)

    @field_validator("passenger")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Enter a passenger name")
        return value


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/healthz")
def health():
    return {"status": "alive"}


@app.get("/readyz")
def ready():
    try:
        with app.state.db.connection() as conn:
            conn.execute("SELECT reference FROM bookings LIMIT 0")
    except Exception as exc:
        raise HTTPException(503, "Booking database unavailable") from exc
    return {"status": "ready"}


@app.get("/api/events")
def events(response: Response):
    cache = app.state.cache
    cache_status = "MISS"
    try:
        cached = cache.get(CATALOG_KEY)
        if cached is not None:
            result = json.loads(cached)
            response.headers["X-Cache"] = "HIT"
            return result
    except (RedisError, ValueError):
        cache_status = "BYPASS"

    with app.state.db.connection() as conn:
        rows = conn.execute("SELECT * FROM events ORDER BY id").fetchall()

    if cache_status == "MISS":
        try:
            cache.setex(CATALOG_KEY, 60, json.dumps(rows))
        except RedisError:
            cache_status = "BYPASS"
    response.headers["X-Cache"] = cache_status
    return rows


@app.get("/api/events/{event_id}/seats")
def seats(event_id: int, response: Response):
    response.headers["Cache-Control"] = "no-store"
    with app.state.db.connection() as conn:
        rows = conn.execute(
            """
            SELECT s.seat_no, b.reference IS NULL AS available
            FROM seats s
            LEFT JOIN bookings b USING (event_id, seat_no)
            WHERE s.event_id = %s
            ORDER BY s.seat_no
            """,
            (event_id,),
        ).fetchall()
        if not rows:
            raise HTTPException(404, "Event has no seat map")
        return rows


@app.post("/api/events/{event_id}/bookings", status_code=201)
def book(event_id: int, body: BookingRequest):
    with app.state.db.connection() as conn:
        seat = conn.execute(
            "SELECT 1 FROM seats WHERE event_id = %s AND seat_no = %s",
            (event_id, body.seat_no),
        ).fetchone()
        if not seat:
            raise HTTPException(404, "Seat does not exist for this event")

        booking = conn.execute(
            """
            INSERT INTO bookings (reference, event_id, seat_no, passenger)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (event_id, seat_no) DO NOTHING
            RETURNING reference, event_id, seat_no, passenger
            """,
            (uuid4(), event_id, body.seat_no, body.passenger),
        ).fetchone()
        if not booking:
            raise HTTPException(409, "That seat has already been booked")
    return booking
