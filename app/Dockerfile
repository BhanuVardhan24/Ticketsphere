# Stage 1: Build dependencies
FROM python:3.13-slim-trixie AS builder

WORKDIR /build

ENV PIP_NO_CACHE_DIR=1

COPY requirements.txt .

RUN python -m pip install --upgrade pip \
    && python -m pip install \
        --target=/install \
        -r requirements.txt


# Stage 2: Runtime image
FROM python:3.13-slim-trixie AS runtime

WORKDIR /srv

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/opt/dependencies

# Update Debian packages
RUN apt-get update \
    && apt-get upgrade -y \
    && apt-get install -y --no-install-recommends \
        libssl3t64 \
        openssl \
        openssl-provider-legacy \
        libzstd1 \
    && rm -rf /var/lib/apt/lists/*

# Verify minimum patched versions
RUN set -eux; \
    for package in libssl3t64 openssl openssl-provider-legacy; do \
        version=$(dpkg-query -W -f='${Version}' "$package"); \
        echo "$package: $version"; \
        dpkg --compare-versions "$version" ge '3.5.10-1~deb13u1'; \
    done; \
    version=$(dpkg-query -W -f='${Version}' libzstd1); \
    echo "libzstd1: $version"; \
    dpkg --compare-versions "$version" ge '1.5.7+dfsg-1+deb13u1'

# Remove build-time package management tools
RUN python -m pip uninstall -y pip \
    && rm -rf /usr/local/lib/python3.13/ensurepip

COPY --from=builder /install /opt/dependencies

COPY main.py .
COPY async_payments.py .
COPY booking_services.py .
COPY dispatcher.py .
COPY worker.py .
COPY instrumentation.py .

COPY static ./static

USER 10001:10001

EXPOSE 8080

CMD ["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]