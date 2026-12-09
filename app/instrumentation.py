from time import perf_counter

from fastapi import FastAPI
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Histogram,
    generate_latest,
)
from prometheus_client.core import CounterMetricFamily, GaugeMetricFamily
from starlette.responses import Response


class PoolCollector:
    def __init__(self, pool_getter):
        self.pool_getter = pool_getter

    def collect(self):
        pool = self.pool_getter()
        if pool is None:
            return

        stats = pool.get_stats()
        gauges = (
            ("pool_size", "size", "Current pool size."),
            ("pool_available", "available", "Connections available for checkout."),
            ("pool_max", "max", "Maximum configured pool size."),
            ("requests_waiting", "requests_waiting", "Requests currently queued."),
        )
        for key, suffix, description in gauges:
            if key in stats:
                yield GaugeMetricFamily(
                    f"ticketsphere_db_pool_{suffix}",
                    description,
                    value=stats[key],
                )

        yield CounterMetricFamily(
            "ticketsphere_db_pool_requests_queued",
            "Requests that entered the pool wait queue.",
            value=stats.get("requests_queued", 0),
        )
        yield CounterMetricFamily(
            "ticketsphere_db_pool_wait_seconds",
            "Cumulative time spent waiting for a pool connection.",
            value=stats.get("requests_wait_ms", 0) / 1000,
        )


class RequestMetricsMiddleware:
    def __init__(self, app, requests, duration):
        self.app = app
        self.requests = requests
        self.duration = duration

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"] == "/metrics":
            await self.app(scope, receive, send)
            return

        started = perf_counter()
        status = 500

        async def capture_status(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, capture_status)
        finally:
            route = getattr(scope.get("route"), "path", "unmatched")
            method = scope["method"]
            self.requests.labels(method, route, str(status)).inc()
            self.duration.labels(method, route).observe(perf_counter() - started)


def install_metrics(app: FastAPI, pool_getter=None):
    registry = CollectorRegistry()
    requests = Counter(
        "ticketsphere_http_requests_total",
        "HTTP requests handled by this process.",
        ("method", "route", "status"),
        registry=registry,
    )
    duration = Histogram(
        "ticketsphere_http_request_duration_seconds",
        "HTTP request duration in seconds.",
        ("method", "route"),
        buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
        registry=registry,
    )
    if pool_getter is not None:
        registry.register(PoolCollector(pool_getter))

    app.add_middleware(
        RequestMetricsMiddleware,
        requests=requests,
        duration=duration,
    )

    @app.get("/metrics", include_in_schema=False)
    def metrics():
        return Response(
            content=generate_latest(registry),
            headers={"Content-Type": CONTENT_TYPE_LATEST},
        )