from __future__ import annotations

import os
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .brief_builder import assemble_review
from .llm_extractor import extract_with_llm, get_configured_provider_name
from .models import ReviewRequest, ReviewResponse, SampleMessage
from .offline_extractor import extract_offline_proposals
from .samples import SAMPLE_MESSAGES
from .security import SlidingWindowRateLimiter, get_client_ip
from .validator import validate_proposed_items

load_dotenv()

MAX_REQUEST_BODY_BYTES = int(os.getenv("MAX_REQUEST_BODY_BYTES", "65536"))
RATE_LIMIT_MAX_REQUESTS = int(os.getenv("RATE_LIMIT_MAX_REQUESTS", "30"))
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
    description="Turns vague client messages into verified project briefs without guessing.",
    version="0.2.0",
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
        try:
            if int(content_length) > MAX_REQUEST_BODY_BYTES:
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
    if request.url.path == "/api/review":
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/api/health")
def health() -> dict[str, object]:
    provider = get_configured_provider_name()
    return {
        "status": "ok",
        "version": "0.2.0",
        "ai_configured": provider is not None,
        "provider": provider,
        "mode_default": "ai_verified" if provider else "limited_offline",
    }


@app.get("/api/samples", response_model=list[SampleMessage])
def get_samples() -> list[SampleMessage]:
    return SAMPLE_MESSAGES


@app.post("/api/review", response_model=ReviewResponse)
async def review_message(payload: ReviewRequest, request: Request) -> ReviewResponse:
    client_ip = get_client_ip(request, trust_proxy_headers=TRUST_PROXY_HEADERS)
    allowed, retry_after = review_rate_limiter.check(client_ip)
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Too many review requests. Please wait a moment and try again.",
            headers={"Retry-After": str(retry_after)},
        )

    original_text = payload.message.strip()
    if not original_text:
        raise HTTPException(status_code=400, detail="Please paste a client message to review.")

    mode: str = "limited_offline"
    provider_used: str | None = None
    mode_notice: str = (
        "Limited Offline Mode — AI extraction is off or unconfigured. "
        "Code rules are still flagging vague words (English + Hinglish), checking dates/counts/budgets, "
        "verifying exact quotes, and catching missing slots, but nuanced deliverables or responsibilities "
        "in free text may need manual review."
    )

    proposals = []
    if not payload.force_offline and get_configured_provider_name() is not None:
        llm_result = await extract_with_llm(original_text)
        if llm_result.error is None and llm_result.proposals:
            proposals = llm_result.proposals
            mode = "ai_verified"
            provider_used = llm_result.provider
            mode_notice = (
                f"AI-assisted extraction ({llm_result.provider}) checked by all 4 deterministic code rules "
                "(Quote, Vague-word, Value, Blank)."
            )
        else:
            proposals = extract_offline_proposals(original_text)
            if llm_result.error:
                mode_notice = f"Limited Offline Mode — {llm_result.error} Code rules are still verifying vague words, dates, numbers, and missing slots."
    else:
        proposals = extract_offline_proposals(original_text)

    validated_items, audit = validate_proposed_items(original_text, proposals)
    slots, all_items, readiness, brief_fields, checklist, questions = assemble_review(
        original_text, validated_items
    )

    return ReviewResponse(
        original_text=original_text,
        mode=mode,  # type: ignore[arg-type]
        mode_notice=mode_notice,
        provider_used=provider_used,
        readiness=readiness,
        slots=slots,
        items=all_items,
        brief_fields=brief_fields,
        checklist=checklist,
        questions=questions,
        audit=audit,
    )
