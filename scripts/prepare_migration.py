import base64
import json
import subprocess


def execute(*args, input_data=None):
    result = subprocess.run(
        list(args),
        input=input_data,
        capture_output=True,
        text=True,
        check=False,
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"Command failed: {' '.join(args[:3])}"
        )

    return result.stdout.strip()


def encode(value):
    return base64.b64encode(value.encode()).decode()


def main():
    context = execute(
        "kubectl",
        "config",
        "current-context",
    )

    if context != "ticketsphere-mumbai":
        raise RuntimeError("Unexpected cluster context")

    host = execute(
        "terraform",
        "-chdir=infra/data",
        "output",
        "-raw",
        "postgres_host",
    )

    arn = execute(
        "terraform",
        "-chdir=infra/data",
        "output",
        "-raw",
        "postgres_master_secret_arn",
    )

    credentials = json.loads(
        execute(
            "aws",
            "--profile",
            "Ticketsphere",
            "--region",
            "ap-south-1",
            "secretsmanager",
            "get-secret-value",
            "--secret-id",
            arn,
            "--query",
            "SecretString",
            "--output",
            "text",
        )
    )

    secret = {
        "apiVersion": "v1",
        "kind": "Secret",
        "metadata": {
            "name": "ticketsphere-migration",
            "namespace": "ticketsphere",
        },
        "type": "Opaque",
        "data": {
            "PGHOST": encode(host),
            "PGUSER": encode(credentials["username"]),
            "PGPASSWORD": encode(credentials["password"]),
            "PGDATABASE": encode("ticketsphere"),
        },
    }

    execute(
        "kubectl",
        "apply",
        "--server-side",
        "-f",
        "-",
        input_data=json.dumps(secret),
    )

    print("Temporary migration secret created")


if __name__ == "__main__":
    main()