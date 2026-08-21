"""End-to-end contract tests for version-one HTTP routes."""

from typing import Any

from fastapi.testclient import TestClient

from fitness_coach import __version__
from tests.api.conftest import squat_payload


def start(client: TestClient, session_id: str = "api-session") -> None:
    response = client.post(
        "/v1/exercises/squat/sessions",
        json={"session_id": session_id, "started_at_ms": 0},
    )
    assert response.status_code == 201


def test_health_catalog_and_openapi(client: TestClient) -> None:
    live = client.get("/health/live")
    ready = client.get("/health/ready")
    catalog = client.get("/v1/exercises")
    schema = client.get("/openapi.json")

    assert live.json() == {
        "status": "ok",
        "service": "fitness-coach",
        "version": __version__,
    }
    assert ready.status_code == 200
    assert ready.json()["exercises_registered"] == 3
    assert [item["exercise_id"] for item in catalog.json()] == [
        "push_up",
        "squat",
        "vertical_jump",
    ]
    squat = catalog.json()[0]
    assert squat["content"]["camera"]["preferred_view"] == "side"
    asset = squat["content"]["demonstrations"][0]
    assert asset["media_url"].startswith("/assets/media/")
    assert asset["ownership"] == "owned"
    assert len(asset["checksum_sha256"]) == 64
    assert "/v1/sessions/{session_id}/frames" in schema.json()["paths"]


def test_workout_home_and_assets_are_served(client: TestClient) -> None:
    home = client.get("/")
    stylesheet = client.get("/assets/app.css")
    application = client.get("/assets/app.js")
    replay = client.get("/assets/replay.js")
    catalog_module = client.get("/assets/catalog.js")
    reference_player = client.get("/assets/reference-player.js")
    squat_media = client.get("/assets/media/squat_reference_v1.webm")
    jump_media = client.get("/assets/media/vertical_jump_reference_v1.webm")
    favicon = client.get("/favicon.ico")
    review = client.get("/review")
    review_script = client.get("/assets/review.js")

    assert home.status_code == 200
    assert "Jump Jump · Live movement coach" in home.text
    assert 'id="camera"' in home.text
    assert 'id="pause-button"' in home.text
    assert stylesheet.status_code == 200
    assert "--accent:" in stylesheet.text
    assert application.status_code == 200
    assert "class WorkoutApp" in application.text
    assert "const EXERCISES" not in application.text
    assert replay.status_code == 200
    assert "class PoseReplayBuffer" in replay.text
    assert catalog_module.status_code == 200
    assert "renderExerciseCards" in catalog_module.text
    assert reference_player.status_code == 200
    assert "class ReferencePlayer" in reference_player.text
    assert squat_media.headers["content-type"].startswith("video/webm")
    assert jump_media.headers["content-type"].startswith("video/webm")
    assert favicon.status_code == 204
    assert not favicon.content
    assert review.status_code == 200
    assert "Authorized review" in review.text
    assert "sessionStorage" not in review_script.text


def test_operational_headers_metrics_and_payload_limit(client: TestClient) -> None:
    response = client.get("/health/live", headers={"X-Request-ID": "trace-123"})
    assert response.headers["X-Request-ID"] == "trace-123"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"

    generated = client.get("/health/live", headers={"X-Request-ID": "not valid!"})
    assert generated.headers["X-Request-ID"] != "not valid!"
    assert len(generated.headers["X-Request-ID"]) == 32

    metrics = client.get("/internal/metrics")
    assert metrics.status_code == 200
    assert metrics.json()["requests_total"] >= 3
    assert metrics.json()["responses_by_status"]["2xx"] >= 2

    oversized = client.post(
        "/v1/exercises/squat/sessions",
        content=b"{}",
        headers={"Content-Length": "1000001", "Content-Type": "application/json"},
    )
    assert oversized.status_code == 413
    assert oversized.json()["code"] == "payload_too_large"


def test_complete_http_session_and_history(client: TestClient) -> None:
    start(client)
    frames = [(0, 170), (100, 150), (200, 95), (300, 110), (700, 165)]
    last: dict[str, Any] = {}
    for timestamp_ms, angle in frames:
        response = client.post(
            "/v1/sessions/api-session/frames",
            json=squat_payload(timestamp_ms, angle),
        )
        assert response.status_code == 200
        last = response.json()

    assert last["events"][0]["event_type"] == "repetition"
    snapshot = client.get("/v1/sessions/api-session/snapshot")
    assert snapshot.json()["repetitions"] == 1

    finished = client.post("/v1/sessions/api-session/finish", json={"ended_at_ms": 800})
    assert finished.status_code == 200
    assert finished.json()["summary"]["repetitions"] == 1
    assert finished.json()["sets"][0]["repetitions"] == 1
    assert client.get("/v1/history/api-session").json() == finished.json()
    assert client.get("/v1/history?exercise_id=squat").json() == [finished.json()]
    deleted = client.delete("/v1/history/api-session")
    assert deleted.status_code == 204
    assert client.get("/v1/history/api-session").status_code == 404


def test_api_maps_domain_errors_and_validates_payloads(client: TestClient) -> None:
    missing_exercise = client.post(
        "/v1/exercises/missing/sessions",
        json={"session_id": "missing", "started_at_ms": 0},
    )
    assert missing_exercise.status_code == 404
    assert missing_exercise.json()["code"] == "not_found"

    start(client, "duplicate")
    duplicate = client.post(
        "/v1/exercises/squat/sessions",
        json={"session_id": "duplicate", "started_at_ms": 0},
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "conflict"

    payload = squat_payload(0, 170)
    payload["landmarks"].append(payload["landmarks"][0])
    invalid = client.post("/v1/sessions/duplicate/frames", json=payload)
    assert invalid.status_code == 422

    valid = squat_payload(0, 170)
    assert client.post("/v1/sessions/duplicate/frames", json=valid).status_code == 200
    chronology = client.post("/v1/sessions/duplicate/frames", json=valid)
    assert chronology.status_code == 409
    assert chronology.json()["code"] == "conflict"

    missing_session = client.get("/v1/sessions/absent/snapshot")
    assert missing_session.status_code == 404


def test_abort_returns_no_content_and_writes_no_history(client: TestClient) -> None:
    start(client, "abort-me")

    response = client.delete("/v1/sessions/abort-me")

    assert response.status_code == 204
    assert not response.content
    assert client.get("/v1/history").json() == []
