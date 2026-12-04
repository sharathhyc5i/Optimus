from datetime import UTC, datetime, timedelta

import jwt
from app.core.config import Settings
from app.core.security import ALGORITHM, issue_token
from fastapi.testclient import TestClient


def test_dev_session_issues_working_token(client: TestClient) -> None:
    session = client.post("/api/v1/auth/dev-session").json()
    assert session["token_type"] == "bearer"
    me = client.get("/api/v1/me", headers={"Authorization": f"Bearer {session['access_token']}"})
    assert me.status_code == 200
    assert me.json()["id"] == session["user_id"]


def test_protected_route_requires_token(client: TestClient) -> None:
    response = client.get("/api/v1/me")
    assert response.status_code == 401
    assert response.headers["content-type"].startswith("application/problem+json")


def test_garbage_token_rejected(client: TestClient) -> None:
    response = client.get("/api/v1/me", headers={"Authorization": "Bearer not-a-jwt"})
    assert response.status_code == 401


def test_expired_token_rejected(client: TestClient, settings: Settings) -> None:
    expired = jwt.encode(
        {
            "sub": "00000000-0000-4000-8000-000000000001",
            "aud": settings.auth_jwt_audience,
            "exp": datetime.now(UTC) - timedelta(minutes=5),
        },
        settings.auth_secret.get_secret_value(),
        algorithm=ALGORITHM,
    )
    response = client.get("/api/v1/me", headers={"Authorization": f"Bearer {expired}"})
    assert response.status_code == 401


def test_wrong_signature_rejected(client: TestClient, settings: Settings) -> None:
    forged = jwt.encode(
        {
            "sub": "00000000-0000-4000-8000-000000000001",
            "aud": settings.auth_jwt_audience,
            "exp": datetime.now(UTC) + timedelta(minutes=5),
        },
        "attacker-secret-attacker-secret-0000",
        algorithm=ALGORITHM,
    )
    response = client.get("/api/v1/me", headers={"Authorization": f"Bearer {forged}"})
    assert response.status_code == 401


def test_wrong_audience_rejected(client: TestClient, settings: Settings) -> None:
    token = jwt.encode(
        {
            "sub": "00000000-0000-4000-8000-000000000001",
            "aud": "someone-else",
            "exp": datetime.now(UTC) + timedelta(minutes=5),
        },
        settings.auth_secret.get_secret_value(),
        algorithm=ALGORITHM,
    )
    assert client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_dev_session_disabled_returns_404(settings: Settings) -> None:
    from app.main import create_app

    closed = settings.model_copy(update={"auth_dev_session_enabled": False})
    with TestClient(create_app(closed)) as client:
        assert client.post("/api/v1/auth/dev-session").status_code == 404


def test_issue_token_roundtrip(settings: Settings) -> None:
    import uuid

    from app.core.security import decode_token

    user = uuid.uuid4()
    assert decode_token(settings, issue_token(settings, user)) == user
