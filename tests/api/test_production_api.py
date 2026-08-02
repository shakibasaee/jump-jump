"""Authentication, ownership, operations, and streaming API tests."""

import json

from fastapi.testclient import TestClient

from fitness_coach.api import create_app
from fitness_coach.application import build_application
from fitness_coach.config import Settings
from tests.api.conftest import squat_payload

ATHLETE_TOKEN = "athlete." + "a" * 40
OTHER_TOKEN = "other." + "b" * 40
OPERATOR_TOKEN = "operator." + "c" * 40


def authenticated_client() -> TestClient:
    credentials = [
        {
            "credential_id": "athlete",
            "token": ATHLETE_TOKEN,
            "subject_id": "athlete-1",
            "tenant_id": "tenant-a",
            "roles": ["athlete"],
        },
        {
            "credential_id": "other",
            "token": OTHER_TOKEN,
            "subject_id": "athlete-2",
            "tenant_id": "tenant-a",
            "roles": ["athlete"],
        },
        {
            "credential_id": "operator",
            "token": OPERATOR_TOKEN,
            "subject_id": "operator-1",
            "tenant_id": "tenant-a",
            "roles": ["operator"],
        },
    ]
    settings = Settings(
        auth_enabled=True,
        auth_credentials_json=json.dumps(credentials),
        _env_file=None,
    )
    return TestClient(create_app(build_application(settings, load_plugins=False)))


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_http_auth_role_and_session_ownership() -> None:
    client = authenticated_client()
    assert client.get("/health/live").status_code == 200
    denied = client.get("/v1/exercises")
    assert denied.status_code == 401
    assert denied.headers["WWW-Authenticate"] == "Bearer"
    assert client.get("/v1/exercises", headers=bearer(ATHLETE_TOKEN)).status_code == 200

    started = client.post(
        "/v1/exercises/squat/sessions",
        headers=bearer(ATHLETE_TOKEN),
        json={"session_id": "owned", "started_at_ms": 0},
    )
    assert started.status_code == 201
    assert (
        client.get(
            "/v1/sessions/owned/snapshot", headers=bearer(OTHER_TOKEN)
        ).status_code
        == 403
    )
    grant = client.post(
        "/v1/sessions/owned/access",
        headers=bearer(ATHLETE_TOKEN),
        json={"subject_id": "athlete-2"},
    )
    assert grant.status_code == 204
    assert (
        client.get(
            "/v1/sessions/owned/snapshot", headers=bearer(OTHER_TOKEN)
        ).status_code
        == 200
    )
    assert (
        client.get("/internal/dashboard", headers=bearer(ATHLETE_TOKEN)).status_code
        == 403
    )
    dashboard = client.get(
        "/internal/dashboard", headers=bearer(OPERATOR_TOKEN)
    )
    assert dashboard.status_code == 200
    assert dashboard.json()["storage_backend"] == "memory"


def test_authenticated_websocket_stream_and_prometheus() -> None:
    client = authenticated_client()
    client.post(
        "/v1/exercises/squat/sessions",
        headers=bearer(ATHLETE_TOKEN),
        json={"session_id": "streamed", "started_at_ms": 0},
    )
    with client.websocket_connect("/v1/sessions/streamed/stream") as websocket:
        websocket.send_json({"token": ATHLETE_TOKEN})
        websocket.send_json(squat_payload(0, 170))
        assert websocket.receive_json()["frame_timestamp_ms"] == 0

    metrics = client.get(
        "/internal/metrics/prometheus", headers=bearer(OPERATOR_TOKEN)
    )
    assert metrics.status_code == 200
    assert "fitness_coach_frames_total 1" in metrics.text
