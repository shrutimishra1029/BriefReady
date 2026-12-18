from __future__ import annotations

import asyncio
import pytest
from fastapi.testclient import TestClient

import app.llm_extractor as llm_extractor
import app.main as main_module
from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    main_module.review_rate_limiter.reset()
    yield
    main_module.review_rate_limiter.reset()


def test_health_endpoint():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert "mode_default" in data


def test_samples_endpoint():
    resp = client.get("/api/samples")
    assert resp.status_code == 200
    samples = resp.json()
    assert len(samples) >= 5
    assert any(s["id"] == "cake-shop" for s in samples)


def test_review_endpoint_offline_mode():
    resp = client.post(
        "/api/review",
        json={
            "message": "Hi, I need a modern 5-page website for my cake shop with online ordering. I will send my logo. Want it done quickly.",
            "force_offline": True,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["mode"] == "limited_offline"
    assert data["readiness"]["confirmed_count"] == 4
    assert data["readiness"]["unclear_count"] == 2
    assert data["readiness"]["missing_count"] == 4
    assert data["readiness"]["badge"] == "Not ready to quote"
    assert len(data["slots"]) == 7
    assert len(data["questions"]) <= 6


def test_review_endpoint_rejects_blank_message():
    resp = client.post("/api/review", json={"message": "   "})
    assert resp.status_code == 400


def test_security_headers_present():
    health_resp = client.get("/api/health")
    assert health_resp.headers["X-Content-Type-Options"] == "nosniff"
    assert health_resp.headers["X-Frame-Options"] == "DENY"
    assert health_resp.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "camera=()" in health_resp.headers["Permissions-Policy"]

    review_resp = client.post(
        "/api/review",
        json={"message": "Need a 5-page site by 20 January", "force_offline": True},
    )
    assert review_resp.status_code == 200
    assert review_resp.headers["Cache-Control"] == "no-store"


def test_cors_blocks_untrusted_vercel_origin():
    allowed = client.options(
        "/api/review",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"

    blocked = client.options(
        "/api/review",
        headers={
            "Origin": "https://evil-attacker.vercel.app",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert blocked.headers.get("access-control-allow-origin") is None


def test_review_rate_limit_enforced(monkeypatch):
    tight_limiter = main_module.SlidingWindowRateLimiter(max_requests=2, window_seconds=60)
    monkeypatch.setattr(main_module, "review_rate_limiter", tight_limiter)

    payload = {"message": "Need a 3-page site by 20 January", "force_offline": True}
    assert client.post("/api/review", json=payload).status_code == 200
    assert client.post("/api/review", json=payload).status_code == 200

    limited = client.post("/api/review", json=payload)
    assert limited.status_code == 429
    assert "Retry-After" in limited.headers


def test_oversized_payload_rejected():
    huge_payload = '{"message": "' + ("a" * 70_000) + '", "force_offline": true}'
    resp = client.post(
        "/api/review",
        content=huge_payload,
        headers={"Content-Type": "application/json"},
    )
    assert resp.status_code == 413


def test_gemini_uses_header_not_query_param(monkeypatch):
    captured: dict[str, object] = {}

    class DummyResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, object]:
            return {"candidates": [{"content": {"parts": [{"text": '{"items": []}'}]}}]}

    class DummyClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb) -> None:
            return None

        async def post(self, url: str, **kwargs):
            captured["url"] = url
            captured["headers"] = kwargs.get("headers", {})
            captured["params"] = kwargs.get("params")
            return DummyResponse()

    monkeypatch.setattr(llm_extractor.httpx, "AsyncClient", DummyClient)

    result = asyncio.run(llm_extractor._call_gemini("secret-test-key", "gemini-2.5-flash", "Need a logo"))
    assert result == '{"items": []}'
    assert captured["params"] is None
    assert captured["headers"]["x-goog-api-key"] == "secret-test-key"
    assert "generativelanguage.googleapis.com" in str(captured["url"])
    assert "secret-test-key" not in str(captured["url"])

    # AQ.-prefixed Google AI Studio / Vertex Express keys route to aiplatform.googleapis.com
    result_aq = asyncio.run(llm_extractor._call_gemini("AQ.Ab8RN6TestKey", "gemini-2.5-flash", "Need a logo"))
    assert result_aq == '{"items": []}'
    assert "aiplatform.googleapis.com/v1/publishers/google/models/gemini-2.5-flash" in str(captured["url"])
    assert captured["headers"]["x-goog-api-key"] == "AQ.Ab8RN6TestKey"

    with pytest.raises(ValueError):
        asyncio.run(llm_extractor._call_gemini("secret-test-key", "../evil", "Need a logo"))
