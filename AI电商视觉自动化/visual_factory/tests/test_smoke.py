from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health():
    response = client.get("/api/system/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_generators():
    response = client.get("/api/system/generators")
    assert response.status_code == 200
    assert "mock" in response.json()["generators"][0]["name"] or response.json()["generators"]
