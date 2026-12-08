import json
import os
import time

import boto3
import psycopg
from async_payments import expire_reservations
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from psycopg.rows import dict_row

DATABASE_URL = os.environ["DATABASE_URL"]
QUEUE_URL = os.environ["PAYMENT_QUEUE_URL"]

sqs = boto3.client(
    "sqs",
    region_name=os.getenv("AWS_REGION", "ap-south-1"),
    config=Config(
        connect_timeout=3,
        read_timeout=5,
        retries={"total_max_attempts": 2},
    ),
)


def log(event, **fields):
    print(
        json.dumps({
            "service": "payment-dispatcher",
            "event": event,
            **fields,
        }),
        flush=True,
    )


def publish_one(conn):
    event = conn.execute(
        """
        SELECT id, payment_id, attempt
        FROM payment_outbox
        WHERE published_at IS NULL
        ORDER BY created_at
        LIMIT 1
        FOR UPDATE SKIP LOCKED
        """
    ).fetchone()

    if not event:
        return False

    body = {
        "payment_id": str(event["payment_id"]),
        "attempt": event["attempt"],
    }

    result = sqs.send_message(
        QueueUrl=QUEUE_URL,
        MessageBody=json.dumps(body),
    )

    conn.execute(
        """
        UPDATE payment_outbox
        SET published_at = now()
        WHERE id = %s
        """,
        (event["id"],),
    )

    log(
        "payment_published",
        payment_id=body["payment_id"],
        attempt=body["attempt"],
        message_id=result["MessageId"],
    )

    return True


def main():
    log("dispatcher_started")

    next_cleanup = 0

    while True:
        try:
            with psycopg.connect(
                DATABASE_URL,
                row_factory=dict_row,
                connect_timeout=5,
            ) as conn:

                while True:
                    if time.monotonic() >= next_cleanup:
                        with conn.transaction():
                            expired = expire_reservations(conn)

                        if expired:
                            log(
                                "reservations_expired",
                                count=expired,
                            )

                        next_cleanup = time.monotonic() + 10

                    with conn.transaction():
                        published = publish_one(conn)

                    if not published:
                        time.sleep(1)

        except (psycopg.Error, BotoCoreError, ClientError) as error:
            log(
                "dispatcher_error",
                error_type=type(error).__name__,
            )

            time.sleep(5)


if __name__ == "__main__":
    main()