import base64
import json
import secrets
import subprocess
from urllib.parse import quote


def command(*args, stdin=None):
    result = subprocess.run(
        list(args),
        input=stdin,
        capture_output=True,
        text=True,
        check=False,
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"Command failed: {' '.join(args[:3])}"
        )

    return result.stdout.strip()


def aws(*args, stdin=None):
    return command(
        "aws",
        "--profile",
        "Ticketsphere",
        "--region",
        "ap-south-1",
        *args,
        stdin=stdin,
    )


def tf_output(name):
    return command(
        "terraform",
        "-chdir=infra/data",
        "output",
        "-raw",
        name,
    )


def encode(value):
    return base64.b64encode(value.encode()).decode()


def main():
    context = command(
        "kubectl",
        "config",
        "current-context",
    )

    if context != "ticketsphere-mumbai":
        raise RuntimeError("Unexpected Kubernetes context")

    account = aws(
        "sts",
        "get-caller-identity",
        "--query",
        "Account",
        "--output",
        "text",
    )

    if account != "453508536779":
        raise RuntimeError("Unexpected AWS account")

    host = tf_output("postgres_host")
    redis_url = tf_output("redis_url")
    queue_url = tf_output("payment_queue_url")
    master_arn = tf_output("postgres_master_secret_arn")
    runtime_name = tf_output("runtime_secret_name")

    master = json.loads(
        aws(
            "secretsmanager",
            "get-secret-value",
            "--secret-id",
            master_arn,
            "--query",
            "SecretString",
            "--output",
            "text",
        )
    )

    metadata = json.loads(
        aws(
            "secretsmanager",
            "describe-secret",
            "--secret-id",
            runtime_name,
            "--output",
            "json",
        )
    )

    versions = metadata.get("VersionIdsToStages", {})

    has_current = any(
        "AWSCURRENT" in stages
        for stages in versions.values()
    )

    if has_current:
        runtime = json.loads(
            aws(
                "secretsmanager",
                "get-secret-value",
                "--secret-id",
                runtime_name,
                "--query",
                "SecretString",
                "--output",
                "text",
            )
        )

        app_password = runtime["DB_PASSWORD"]

    else:
        runtime = {}
        app_password = secrets.token_hex(32)

    database_url = (
        f"postgresql://ticketsphere_app:"
        f"{quote(app_password, safe='')}@"
        f"{host}:5432/ticketsphere?sslmode=require"
    )

    desired = {
        **runtime,
        "DATABASE_URL": database_url,
        "DB_PASSWORD": app_password,
        "REDIS_URL": redis_url,
        "PAYMENT_QUEUE_URL": queue_url,
        "AWS_REGION": "ap-south-1",
    }

    if desired != runtime:
        aws(
            "secretsmanager",
            "put-secret-value",
            "--secret-id",
            runtime_name,
            "--secret-string",
            "file:///dev/stdin",
            stdin=json.dumps(desired),
        )

    bootstrap = {
        "apiVersion": "v1",
        "kind": "Secret",
        "metadata": {
            "name": "ticketsphere-db-bootstrap",
            "namespace": "ticketsphere",
        },
        "type": "Opaque",
        "data": {
            "PGHOST": encode(host),
            "PGUSER": encode(master["username"]),
            "PGPASSWORD": encode(master["password"]),
            "PGDATABASE": encode("ticketsphere"),
            "APP_PASSWORD": encode(app_password),
            "DATABASE_URL": encode(database_url),
            "REDIS_URL": encode(redis_url),
        },
    }

    command(
        "kubectl",
        "apply",
        "--server-side",
        "-f",
        "-",
        stdin=json.dumps(bootstrap),
    )

    print("Runtime secret configured successfully")
    print("Temporary bootstrap secret created")
    print("No credential values printed")


if __name__ == "__main__":
    main()