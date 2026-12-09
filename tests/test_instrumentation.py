from fastapi import FastAPI
from fastapi.testclient import TestClient
from instrumentation import install_metrics


def test_metrics_group_requests_by_route_template():
    app = FastAPI()
    install_metrics(app)

    @app.get("/events/{event_id}")
    def event(event_id: int):
        return {"id": event_id}

    with TestClient(app) as client:
        assert client.get("/events/123456").status_code == 200
        assert client.get("/events/654321").status_code == 200
        response = client.get("/metrics")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    assert (
        'ticketsphere_http_requests_total{method="GET",'
        'route="/events/{event_id}",status="200"} 2.0'
    ) in response.text
    assert "ticketsphere_http_request_duration_seconds_bucket" in response.text
    assert "/events/123456" not in response.text
    assert "/events/654321" not in response.text