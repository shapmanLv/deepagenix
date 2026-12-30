import os

os.environ.setdefault("DEEPAGENIX_DATABASE_URL", "postgresql+psycopg://test:test@localhost/test")
os.environ.setdefault("DEEPAGENIX_APP_ORIGIN", "http://localhost:8080")

from fastapi.testclient import TestClient

from app.main import app


def test_health_and_request_id():
    response = TestClient(app).get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["x-request-id"]


def test_errors_do_not_expose_details():
    response = TestClient(app).get("/not-found?secret=private-value")
    assert response.status_code == 404
    assert "private-value" not in response.text
    assert response.json()["request_id"] == response.headers["x-request-id"]
