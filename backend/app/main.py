from __future__ import annotations

import os
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response

from .benchmark_suite import run_20_request_benchmark
from .brief_builder import assemble_review
from .conflict_detector import detect_conflicts
from .llm_extractor import extract_with_llm, get_configured_provider_name
from .models import (
    BenchmarkResponse,
    ExportPdfRequest,
    ProfileInfo,
    ProjectProfileId,
    ReplyRequest,
    ReviewRequest,
    ReviewResponse,
    SampleMessage,
    ThreadMessageInput,
)
from .offline_extractor import extract_offline_proposals
from .pdf_exporter import generate_signoff_pdf
from .profiles import PROFILE_LIST, PROFILES, suggest_profile
from .reply_engine import compute_reply_diff
from .samples import SAMPLE_MESSAGES
from .security import SlidingWindowRateLimiter, get_client_ip
from .thread_parser import build_thread_context
from .validator import validate_proposed_items

load_dotenv()

MAX_REQUEST_BODY_BYTES = int(os.getenv("MAX_REQUEST_BODY_BYTES", "65536"))
MAX_EXPORT_BODY_BYTES = int(os.getenv("MAX_EXPORT_BODY_BYTES", "262144"))
RATE_LIMIT_MAX_REQUESTS = int(os.getenv("RATE_LIMIT_MAX_REQUESTS", "40"))
RATE_LIMIT_WINDOW_SECONDS = int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60"))
TRUST_PROXY_HEADERS = os.getenv("TRUST_PROXY_HEADERS", "false").strip().lower() in {
    "1",
    "true",
    "yes",
}

review_rate_limiter = SlidingWindowRateLimiter(
    max_requests=RATE_LIMIT_MAX_REQUESTS,
    window_seconds=RATE_LIMIT_WINDOW_SECONDS,
)

app = FastAPI(
    title="BriefReady API",
    description="Turns vague client messages and threads into verified project briefs without guessing.",
    version="0.3.0",
)

raw_origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
allowed_origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]
allow_origin_list = ["*"] if "*" in allowed_origins else allowed_origins
allow_origin_regex = os.getenv("ALLOWED_ORIGIN_REGEX", "").strip() or None

app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origin_list,
    allow_origin_regex=allow_origin_regex,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Accept"],
)


@app.middleware("http")
async def security_middleware(request: Request, call_next):
    # Reject oversized request bodies early before JSON deserialization
    content_length = request.headers.get("content-length")
    if content_length is not None:
        max_bytes = (
            MAX_EXPORT_BODY_BYTES
            if request.url.path == "/api/export/pdf"
            else MAX_REQUEST_BODY_BYTES
        )
        try:
            if int(content_length) > max_bytes:
                return JSONResponse(
                    status_code=413,
                    content={"detail": "Request payload is too large."},
                )
        except ValueError:
            return JSONResponse(
                status_code=400,
                content={"detail": "Invalid Content-Length header."},
            )

    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if request.url.path in ("/api/review", "/api/review/reply", "/api/export/pdf"):
        response.headers["Cache-Control"] = "no-store"
    return response


def _enforce_rate_limit(request: Request) -> None:
    client_ip = get_client_ip(request, trust_proxy_headers=TRUST_PROXY_HEADERS)
    allowed, retry_after = review_rate_limiter.check(client_ip)
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Too many review requests. Please wait a moment and try again.",
            headers={"Retry-After": str(retry_after)},
        )


async def _run_full_review(
    *,
    raw_message: str,
    explicit_messages: list[ThreadMessageInput] | None,
    profile: ProjectProfileId,
    force_offline: bool,
) -> ReviewResponse:
    original_text, structured_msgs = build_thread_context(
        raw_message=raw_message,
        explicit_messages=explicit_messages,
    )
    if not original_text:
        raise HTTPException(status_code=400, detail="Please paste a client message to review.")

    mode: str = "limited_offline"
    provider_used: str | None = None
    mode_notice: str = (
        "Limited Offline Mode — AI extraction is off or unconfigured. "
        "Code rules are still verifying exact quotes, English + Hinglish vague words, "
        "dates/counts/budgets, cross-message conflicts, and missing slots."
    )

    proposals = []
    if not force_offline and get_configured_provider_name() is not None:
        llm_result = await extract_with_llm(original_text)
        if llm_result.error is None and llm_result.proposals:
            proposals = llm_result.proposals
            mode = "ai_verified"
            provider_used = llm_result.provider
            mode_notice = (
                f"AI-assisted extraction ({llm_result.provider}) checked by all 4 deterministic code rules "
                "+ Conflict Detector."
            )
        else:
            proposals = extract_offline_proposals(original_text, messages=structured_msgs)
            if llm_result.error:
                mode_notice = (
                    f"Limited Offline Mode — {llm_result.error} "
                    "Code rules are still verifying vague words, dates, numbers, conflicts, and missing slots."
                )
    else:
        proposals = extract_offline_proposals(original_text, messages=structured_msgs)

    validated_items, audit = validate_proposed_items(
        original_text,
        proposals,
        messages=structured_msgs,
    )
    conflicts = detect_conflicts(original_text, validated_items, structured_msgs)
    audit.conflicts_detected = len(conflicts)

    slots, all_items, readiness, brief_fields, checklist, questions = assemble_review(
        original_text,
        validated_items,
        profile=profile,
        conflicts=conflicts,
    )

    suggested = suggest_profile(original_text) if profile == ProjectProfileId.AUTO else None

    return ReviewResponse(
        original_text=original_text,
        mode=mode,  # type: ignore[arg-type]
        mode_notice=mode_notice,
        provider_used=provider_used,
        profile_used=profile,
        profile_label=PROFILES[profile].label,
        suggested_profile=suggested,
        messages=structured_msgs,
        conflicts=conflicts,
        readiness=readiness,
        slots=slots,
        items=all_items,
        brief_fields=brief_fields,
        checklist=checklist,
        questions=questions,
        audit=audit,
    )


@app.get("/api/health")
def health() -> dict[str, object]:
    provider = get_configured_provider_name()
    return {
        "status": "ok",
        "version": "0.3.0",
        "ai_configured": provider is not None,
        "provider": provider,
        "mode_default": "ai_verified" if provider else "limited_offline",
    }


@app.get("/api/samples", response_model=list[SampleMessage])
def get_samples() -> list[SampleMessage]:
    return SAMPLE_MESSAGES


@app.get("/api/profiles", response_model=list[ProfileInfo])
def get_profiles() -> list[ProfileInfo]:
    return PROFILE_LIST


@app.get("/api/benchmark", response_model=BenchmarkResponse)
def get_benchmark() -> BenchmarkResponse:
    return run_20_request_benchmark()


@app.post("/api/review", response_model=ReviewResponse)
async def review_message(payload: ReviewRequest, request: Request) -> ReviewResponse:
    _enforce_rate_limit(request)
    return await _run_full_review(
        raw_message=payload.message,
        explicit_messages=payload.messages,
        profile=payload.profile,
        force_offline=payload.force_offline,
    )


@app.post("/api/review/reply", response_model=ReviewResponse)
async def review_client_reply(payload: ReplyRequest, request: Request) -> ReviewResponse:
    _enforce_rate_limit(request)
    reply_clean = payload.reply_text.strip()
    if not reply_clean:
        raise HTTPException(status_code=400, detail="Please paste the client's reply to re-ingest.")

    before_review = await _run_full_review(
        raw_message=payload.original_text,
        explicit_messages=payload.messages,
        profile=payload.profile,
        force_offline=payload.force_offline,
    )

    merged_inputs: list[ThreadMessageInput] = [
        ThreadMessageInput(
            sender=m.sender,
            timestamp=m.timestamp,
            text=m.text,
            source=m.source,
        )
        for m in before_review.messages
    ]
    merged_inputs.append(
        ThreadMessageInput(
            sender=payload.reply_sender.strip() or "Client Reply",
            timestamp=payload.reply_timestamp,
            text=reply_clean,
            source="client_reply",
        )
    )

    after_review = await _run_full_review(
        raw_message="",
        explicit_messages=merged_inputs,
        profile=payload.profile,
        force_offline=payload.force_offline,
    )

    merged_fields, diff_summary = compute_reply_diff(
        before_review,
        after_review,
        user_edited_fields=payload.user_edited_fields,
    )
    return after_review.model_copy(
        update={
            "brief_fields": merged_fields,
            "reply_diff": diff_summary,
        }
    )


@app.post("/api/export/pdf")
async def export_brief_pdf(payload: ExportPdfRequest, request: Request) -> Response:
    _enforce_rate_limit(request)
    pdf_bytes = generate_signoff_pdf(payload)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": 'attachment; filename="BriefReady_Client_SignOff_Brief.pdf"'
        },
    )
