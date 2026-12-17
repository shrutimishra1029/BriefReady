from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

import app.main as main_module
from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def _reset_rate_limiter():
    main_module.review_rate_limiter.reset()
    yield
    main_module.review_rate_limiter.reset()


def test_profiles_endpoint_returns_all_5_profiles():
    resp = client.get("/api/profiles")
    assert resp.status_code == 200
    ids = [p["id"] for p in resp.json()]
    assert ids == ["auto", "web_app", "branding", "video", "copywriting"]


def test_live_20_request_benchmark_endpoint_passes_100_percent():
    resp = client.get("/api/benchmark")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 20
    assert data["passed"] == 20
    assert data["failed"] == 0
    assert data["pass_rate"] == 100.0
    assert data["zero_unquoted_invariant"] is True


def test_multi_message_whatsapp_thread_detects_conflicts_and_offsets():
    thread = (
        "[10:12 AM] Client: Keep it a simple 1-page site for our bakery, budget ₹15,000. Need it by 25 January.\n"
        "[10:19 AM] Client: Also add a blog, user login, and online checkout.\n"
        "[10:27 AM] Client: Let's make it 5 pages and deliver by 10 January. Budget is ₹28,000."
    )
    resp = client.post("/api/review", json={"message": thread, "force_offline": True})
    assert resp.status_code == 200
    data = resp.json()

    assert len(data["messages"]) == 3
    conflict_types = {c["conflict_type"] for c in data["conflicts"]}
    assert "scope_vs_features" in conflict_types
    assert "scope_count" in conflict_types
    assert "budget" in conflict_types
    assert "deadline" in conflict_types
    assert data["readiness"]["conflict_count"] >= 4
    assert data["readiness"]["badge"] == "Not ready to quote"
    assert data["questions"][0]["is_conflict"] is True

    # Verify both conflict quotes match exact character offsets in combined original_text
    text = data["original_text"]
    for c in data["conflicts"]:
        assert text[c["start_a"] : c["end_a"]] == c["quote_a"]
        assert text[c["start_b"] : c["end_b"]] == c["quote_b"]


def test_explicit_thread_builder_messages_array():
    resp = client.post(
        "/api/review",
        json={
            "messages": [
                {
                    "sender": "Founder",
                    "timestamp": "Day 1",
                    "text": "Build a 5-page site. We will provide all text and photos. 2 rounds of revisions.",
                },
                {
                    "sender": "Founder",
                    "timestamp": "Day 2",
                    "text": "Actually you should write the copy and source photos, and include unlimited revisions.",
                },
            ],
            "force_offline": True,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["messages"]) == 2
    types = {c["conflict_type"] for c in data["conflicts"]}
    assert "responsibility" in types
    assert "revisions" in types


def test_stage2_client_reply_reingestion_provenance_and_diff():
    resp = client.post(
        "/api/review/reply",
        json={
            "original_text": (
                "Hi, I need a modern 5-page website for my cake shop with online ordering. "
                "I will send my logo. Want it done quickly."
            ),
            "reply_text": (
                "Launch deadline is 28 January. Customers will pay via UPI and card. "
                "I will send all text and photos. Budget is ₹30,000 and 2 rounds of revisions."
            ),
            "profile": "auto",
            "force_offline": True,
            "user_edited_fields": {
                "project_goal": "Custom 5-page cake storefront (edited by freelancer)"
            },
        },
    )
    assert resp.status_code == 200
    data = resp.json()

    assert len(data["messages"]) == 2
    assert data["messages"][1]["source"] == "client_reply"
    assert data["reply_diff"] is not None
    assert data["reply_diff"]["confirmed_delta"] > 0
    assert len(data["reply_diff"]["closed_blockers"]) >= 2

    by_slot = {f["slot"]: f for f in data["brief_fields"]}
    assert by_slot["dates_deadlines"]["provenance"] == "client_reply"
    assert by_slot["constraints_budget"]["provenance"] == "client_reply"
    assert by_slot["project_goal"]["provenance"] == "user_edited"
    assert "edited by freelancer" in by_slot["project_goal"]["value"]


def test_project_type_profiles_inject_domain_blockers_and_dual_tone_questions():
    # Video profile catches missing aspect ratio, runtime, and footage
    vid = client.post(
        "/api/review",
        json={
            "message": "Need 4 Instagram reels for our coffee shop by 20 January. Budget is ₹20,000.",
            "profile": "video",
            "force_offline": True,
        },
    )
    assert vid.status_code == 200
    v_data = vid.json()
    assert v_data["profile_used"] == "video"
    missing_text = " ".join(i["summary"].lower() for i in v_data["items"] if i["status"] == "missing")
    assert "aspect ratio" in missing_text
    assert "runtime" in missing_text
    for q in v_data["questions"]:
        assert q["casual_question"] and q["formal_question"]
        assert q["casual_question"] != q["formal_question"]

    # Copywriting profile catches word count + audience/tone
    copy_resp = client.post(
        "/api/review",
        json={
            "message": "Need 5 blog posts for our SaaS product by 30 January. Budget is ₹25,000.",
            "profile": "copywriting",
            "force_offline": True,
        },
    )
    assert copy_resp.status_code == 200
    c_missing = " ".join(i["summary"].lower() for i in copy_resp.json()["items"] if i["status"] == "missing")
    assert "word count" in c_missing
    assert "audience" in c_missing


def test_signoff_pdf_export_returns_valid_pdf_bytes():
    review_resp = client.post(
        "/api/review",
        json={
            "message": (
                "[10:12 AM] Client: Keep it a simple 1-page site for our bakery, budget ₹15,000.\n"
                "[10:19 AM] Client: Also add a blog and online checkout."
            ),
            "force_offline": True,
        },
    )
    assert review_resp.status_code == 200
    rev = review_resp.json()

    pdf_resp = client.post(
        "/api/export/pdf",
        json={
            "project_title": "Bakery Storefront Brief",
            "profile_label": rev["profile_label"],
            "tone": "formal",
            "original_text": rev["original_text"],
            "messages": rev["messages"],
            "readiness": rev["readiness"],
            "brief_fields": rev["brief_fields"],
            "checklist": rev["checklist"],
            "questions": rev["questions"],
            "conflicts": rev["conflicts"],
            "items": rev["items"],
        },
    )
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF-")
    assert len(pdf_resp.content) > 1500
