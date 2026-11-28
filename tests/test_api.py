
from fastapi.testclient import TestClient
from app.backend.main import app


def test_health_endpoint():
    with TestClient(app) as client:
        response = client.get("/health")

        assert response.status_code == 200
        assert response.json()["status"] == "ok"


def test_chat_requires_authentication():
    with TestClient(app) as client:
        response = client.post(
            "/chat",
            json={"message": "Show my accounts"},
        )

        assert response.status_code == 401


def test_login_rejects_invalid_credentials():
    with TestClient(app) as client:
        response = client.post(
            "/login",
            json={
                "username": "alice",
                "password": "wrong-password",
            },
        )

        assert response.status_code == 401
