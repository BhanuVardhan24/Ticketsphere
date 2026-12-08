import json
import os
import time
from uuid import UUID

import boto3
import psycopg
from async_payments import process_message
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from psycopg.rows import dict_row

DATABASE_URL = os.environ["DATABASE_URL"]
QUEUE_URL = os.environ["PAYMENT_QUEUE_URL"]

PAYMENT_DELAY = float(
    os.getenv("PAYMENT_DELAY_SECONDS", "2")
)

sqs = boto3.client(
    "sqs",
    region_name=os.getenv("AWS_REGION", "ap-south-1"),
    config=Config(
        connect_timeout=5,
        read_timeout=30,
        retries={"total_max_attempts": 2},
    ),
)


def log(event, **fields):
    print(
        json.dumps({
            "service": "payment-worker",
            "event": event,
            **fields,
        }),
        flush=True,
    )


def handle_message(message):
    body = json.loads(message["Body"])

    payment_id = UUID(body["payment_id"])
    attempt = int(body["attempt"])

    if attempt < 1:
        raise ValueError("Invalid attempt")

    log(
        "payment_received",
        payment_id=str(payment_id),
        attempt=attempt,
        message_id=message["MessageId"],
        receive_count=message.get("Attributes", {}).get(
            "ApproximateReceiveCount"
        ),
    )

    time.sleep(PAYMENT_DELAY)

    with psycopg.connect(
        DATABASE_URL,
        row_factory=dict_row,
        connect_timeout=5,
    ) as conn:
        result = process_message(
            conn,
            payment_id,
            attempt,
        )

    sqs.delete_message(
        QueueUrl=QUEUE_URL,
        ReceiptHandle=message["ReceiptHandle"],
    )

    log(
        "payment_processed",
        payment_id=str(payment_id),
        attempt=attempt,
        result=result,
    )


def main():
    log("worker_started")

    while True:
        try:
            response = sqs.receive_message(
                QueueUrl=QUEUE_URL,
                MaxNumberOfMessages=1,
                WaitTimeSeconds=20,
                VisibilityTimeout=60,
                MessageSystemAttributeNames=[
                    "ApproximateReceiveCount"
                ],
            )

            for message in response.get("Messages", []):
                try:
                    handle_message(message)

                except (
                    psycopg.Error,
                    BotoCoreError,
                    ClientError,
                    ValueError,
                    KeyError,
                    TypeError,
                    AttributeError,
                ) as error:
                    log(
                        "message_processing_error",
                        message_id=message["MessageId"],
                        error_type=type(error).__name__,
                    )

        except (BotoCoreError, ClientError) as error:
            log(
                "worker_receive_error",
                error_type=type(error).__name__,
            )

            time.sleep(5)


if __name__ == "__main__":
    main()