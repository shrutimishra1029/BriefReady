from __future__ import annotations

import re
from typing import Optional

from .models import RawProposedItem, SlotId, ThreadMessage
from .vague_words import find_vague_spans

# ---------------------------------------------------------------------------
# Deterministic Limited Offline Mode extractor
# Extracts high-precision atomic spans (dates, durations, counts, budgets,
# explicit features, project outputs, responsibilities, revisions, profile-
# specific specs, and English + Hinglish vague words) so BriefReady remains
# genuinely useful with zero API keys. Every proposed item passes through all
# 4 deterministic code verification rules.
# ---------------------------------------------------------------------------

_PROJECT_GOAL_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(
            r"\b(?:(?:landing|portfolio|e-?commerce|business|company|personal|bakery|cake shop|clinic|restaurant|saas|website)\s+)?"
            r"(?:website|web\s*app|web\s*site|site|landing\s+page|mobile\s+app|android\s+app|ios\s+app|"
            r"app|logo|brand\s+identity|brand\s+kit|branding|promo\s+video|explainer\s+video|reel|reels|video\s+edit(?:ing)?|"
            r"pitch\s+deck|brochure|poster|flyer|blog\s+posts?|website\s+copy|ad\s+copy|email\s+sequence|copywriting|product\s+descriptions?|dashboard|store)"
            r"(?:\s+for\s+(?:my|our|a|an|the)?\s*[a-z0-9&'\-]+(?:\s+[a-z0-9&'\-]+){0,3})?",
            re.IGNORECASE,
        ),
        "Project",
    ),
]

_VAGUE_GOAL_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\bsomething\s+(?:digital|online|nice|good|cool)\b", re.IGNORECASE),
    re.compile(r"\b(?:kuch\s+(?:digital|online|bhi))\b", re.IGNORECASE),
]

_SCOPE_PATTERNS: list[re.Pattern[str]] = [
    re.compile(
        r"\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|single)\s*[-]?\s*"
        r"(?:(?:promo|instagram|blog|seo|landing|explainer|product|logo|short|social)\s+)?"
        r"(?:page|pages|pager|screen|screens|concepts?|options?|videos?|reels?|posts?|articles?|"
        r"slides?|banners?|emails?|products?|descriptions?|sections?|deliverables?|designs?|templates?|seconds?|sec|mins?|minutes?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b\d[\d,]*\s*[-]?\s*(?:words?|word\s+articles?|word\s+posts?)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b(?:a\s+)?(?:full|complete)\s+package\b", re.IGNORECASE),
    re.compile(
        r"\b(?:home|about|services?|menu|pricing|blog|portfolio|gallery|contact|checkout|login|dashboard)"
        r"(?:\s*,\s*(?:home|about|services?|menu|pricing|blog|portfolio|gallery|contact|checkout|login|dashboard))+"
        r"(?:\s*(?:,|and|\+)\s*(?:home|about|services?|menu|pricing|blog|portfolio|gallery|contact|checkout|login|dashboard))?\s*(?:pages?|screens?)?\b",
        re.IGNORECASE,
    ),
]

_FEATURE_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bonline\s+ordering\b", re.IGNORECASE), "Online ordering"),
    (re.compile(r"\bcontact\s+form\b", re.IGNORECASE), "Contact form"),
    (re.compile(r"\bbooking\s+(?:form|system|calendar)\b", re.IGNORECASE), "Booking system"),
    (re.compile(r"\bwhatsapp\s+(?:button|chat|integration|order(?:ing)?)\b", re.IGNORECASE), "WhatsApp chat/ordering"),
    (re.compile(r"\b(?:payment\s+gateway|upi(?:\s+and\s+card)?|razorpay|stripe|cash\s+on\s+delivery|cod|card\s+payments?|paypal)\b", re.IGNORECASE), "Payment integration"),
    (re.compile(r"\b(?:user\s+login|authentication|sign\s*up|admin\s+panel|admin\s+dashboard|dashboard|member\s+portal)\b", re.IGNORECASE), "Auth / admin capability"),
    (re.compile(r"\b(?:online\s+checkout|checkout|shopping\s+cart|e-?commerce|blog|newsletter|seo\s+keywords?|seo|analytics|dark\s+mode|search\s+bar|filter(?:s|ing)?|cart|cms)\b", re.IGNORECASE), "Functional feature"),
    (
        re.compile(
            r"\b(?:1080p(?:\s+vertical)?|4k(?:\s+horizontal)?|vertical\s+9:16|9:16(?:\s+vertical)?|16:9(?:\s+landscape)?|"
            r"svg\s*\+\s*png|svg|png|eps|ai\s+files?|vector\s+files?|mp4|pdf|figma\s+file|source\s+files?|editable\s+files?|"
            r"subtitles|captions|voiceover|background\s+music|licensed\s+music|"
            r"b2b\s+founders?|target\s+audience|formal\s+tone|casual\s+tone|conversational\s+tone|google\s+docs?)\b",
            re.IGNORECASE,
        ),
        "Format / technical spec",
    ),
]

_DATE_PATTERNS: list[re.Pattern[str]] = [
    re.compile(
        r"\b(?:by|before|until|till|on|within|in)?\s*"
        r"(?:\d{1,2}(?:st|nd|rd|th)?\s+(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
        r"|(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+\d{1,2}(?:st|nd|rd|th)?"
        r"|\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?"
        r"|\d{4}-\d{2}-\d{2}"
        r"|(?:this|next)\s+(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|week|month)"
        r"|by\s+(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)"
        r"|end\s+of\s+(?:this\s+|the\s+)?(?:week|month)"
        r"|tomorrow)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:in|within|over)?\s*(?:\d+|one|two|three|four|five|six|seven|ten|fifteen|thirty)\s*"
        r"(?:day|days|week|weeks|month|months|hour|hours)\b",
        re.IGNORECASE,
    ),
]

_RESPONSIBILITY_PATTERNS: list[re.Pattern[str]] = [
    re.compile(
        r"\b(?:i|we|client|my\s+team)\s+(?:will|can|'ll)\s+(?:send|share|provide|supply|give|handle|write|upload|arrange|manage)"
        r"\s+[^.!?\n,;]{2,70}",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:you|agency|freelancer|developer|designer)\s+(?:will|should|need\s+to|can|please)?\s*"
        r"(?:write|source|find|provide|handle|manage|set\s*up|buy)\s+[^.!?\n,;]{2,70}",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:hosting|domain|text|copy|photos?|images?|logo|brand\s+assets?|raw\s+footage|script)\s+"
        r"(?:is\s+ready|already\s+ready|will\s+be\s+(?:shared|provided|sent)\s+by\s+\w+|provided\s+by\s+\w+)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:logo|photos?|text|content|images?|footage)\s+(?:main|hum)\s+(?:bhej|de)\s+(?:dunga|dungi|denge)\b",
        re.IGNORECASE,
    ),
]

_BUDGET_PATTERNS: list[re.Pattern[str]] = [
    re.compile(
        r"(?:budget(?:\s+is|\s+of|\s+around|\s+max)?\s*(?:is|of|around|under|up\s+to)?\s*)?"
        r"(?:₹|rs\.?|inr|\$|usd|€|eur|£|gbp)\s*\d[\d,]*(?:\.\d+)?(?:\s*(?:k|lakh|lakhs|thousand))?"
        r"(?:\s*(?:-|to)\s*(?:₹|rs\.?|inr|\$|usd|€|eur|£|gbp)?\s*\d[\d,]*(?:\.\d+)?(?:\s*(?:k|lakh|lakhs|thousand))?)?",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:budget(?:\s+is|\s+around|\s+under)?\s+)?"
        r"\d[\d,]*(?:\.\d+)?\s*(?:k|inr|rs\.?|rupees|usd|dollars|eur|gbp)\b",
        re.IGNORECASE,
    ),
]

_PLATFORM_CONSTRAINT_PATTERNS: list[re.Pattern[str]] = [
    re.compile(
        r"\b(?:must\s+(?:use|be\s+on|run\s+on|work\s+on)|built\s+(?:on|in|with)|using|on)\s+"
        r"(?:shopify|wordpress|webflow|wix|react|next\.?js|flutter|figma|canva|mobile|ios|android)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:shopify|wordpress|webflow|react|next\.?js|flutter|mobile-first|wcag\s*aa)\b",
        re.IGNORECASE,
    ),
]

_DOD_PATTERNS: list[re.Pattern[str]] = [
    re.compile(
        r"\b(?:\d+|one|two|three|four|five|a\s+few|some|unlimited)\s+"
        r"(?:rounds?\s+of\s+)?(?:revisions?|changes?|edits?|iterations?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:final\s+(?:sign-?off|approval|handover|delivery|files?)|"
        r"approved\s+by\s+\w+(?:\s+\w+)?|handover\s+(?:in|via|as)\s+[^.!?\n,;]{2,40}|"
        r"commercial\s+(?:usage\s+)?rights|full\s+(?:copyright|ip)\s+transfer|"
        r"live\s+on\s+our\s+domain|deployed\s+to\s+\w+)\b",
        re.IGNORECASE,
    ),
]

_TIMELINE_VAGUE = {
    "asap", "a.s.a.p", "quickly", "quick", "fast", "soon", "soonish",
    "urgent", "urgently", "immediately", "right away", "at the earliest",
    "earliest", "rush", "sometime", "whenever", "in a bit", "no rush", "shortly",
    "in a couple days", "soon enough",
    "as soon as possible", "jaldi", "jaldi se", "jald", "fatafat",
    "turant", "abhi", "baad mein", "baad me", "baadmein", "aaram se",
    "aram se", "kal parso", "kuch dino mein", "kuch dino me",
}
_BUDGET_VAGUE = {
    "affordable", "cheap", "budget-friendly", "budget friendly",
    "pocket-friendly", "pocket friendly", "reasonable", "nominal",
    "decent price", "as per market", "market rate",
    "sasta", "saste mein", "saste me", "kam budget", "kam price",
    "zyada mehenga nahi", "jyada mehenga nahi", "theek rate",
    "adjust kar lenge", "manage kar lenge", "negotiable", "flexible",
}
_SCOPE_VAGUE = {
    "full package", "complete package", "a few", "few", "some",
    "everything", "sab kuch", "etc", "and all", "and stuff",
    "wagerah", "wagera", "vagerah", "aur bhi", "chota mota", "chhota mota",
    "thoda bahut",
}
_GOAL_VAGUE = {
    "something digital", "something nice", "something good", "kuch", "kuch bhi",
}
_DOD_VAGUE = {
    "unlimited",
}


def _classify_vague_slot(term: str) -> tuple[SlotId, str]:
    t = term.lower()
    if t in _TIMELINE_VAGUE:
        return SlotId.DATES_DEADLINES, f"Vague deadline: {term}"
    if t in _BUDGET_VAGUE:
        return SlotId.CONSTRAINTS_BUDGET, f"Vague budget/constraint: {term}"
    if t in _SCOPE_VAGUE:
        return SlotId.DELIVERABLES_SCOPE, f"Vague scope wording: {term}"
    if t in _GOAL_VAGUE:
        return SlotId.PROJECT_GOAL, f"Vague project goal: {term}"
    if t in _DOD_VAGUE:
        return SlotId.DEFINITION_OF_DONE, f"Unbounded revision/scope term: {term}"
    return SlotId.FEATURES_SPECS, f"Subjective style/quality term: {term}"


def _clean_summary_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip(" .,;:")


def extract_offline_proposals(
    text: str,
    messages: Optional[list[ThreadMessage]] = None,
) -> list[RawProposedItem]:
    """
    Heuristic, zero-AI extractor used in Limited Offline Mode (or as fallback).
    When `messages` contains multiple thread messages, extracts per message so
    later-message updates and contradictions are always surfaced cleanly.
    """
    if messages and len(messages) > 1:
        combined: list[RawProposedItem] = []
        for msg in messages:
            combined.extend(_extract_single_text(msg.text))
        return combined
    return _extract_single_text(text)


def _extract_single_text(text: str) -> list[RawProposedItem]:
    proposals: list[RawProposedItem] = []
    claimed_spans: list[tuple[int, int, SlotId]] = []

    def add_if_new(slot: SlotId, status: str, summary: str, quote: str, start: int, end: int) -> None:
        q = quote.strip(" .,;:")
        if not q or len(q) < 2:
            return
        # Avoid duplicate overlapping matches for the exact same slot
        for cs, ce, cslot in claimed_spans:
            if cslot == slot and not (end <= cs or start >= ce):
                return
        claimed_spans.append((start, end, slot))
        proposals.append(
            RawProposedItem(
                slot=slot,
                status="confirmed" if status == "confirmed" else "unclear",
                summary=summary,
                quote=q,
            )
        )

    # 1. Project goal (concrete)
    for pattern, prefix in _PROJECT_GOAL_PATTERNS:
        for m in pattern.finditer(text):
            quote = _clean_summary_text(m.group(0))
            quote = re.split(
                r"\b(?:with|that|which|and\s+want|by|before|until|within|in\s+\d)\b",
                quote,
                maxsplit=1,
                flags=re.IGNORECASE,
            )[0].strip(" .,;:")
            quote = re.sub(r"\s+\b(?:by|in|on|at|for|to|of|with)$", "", quote, flags=re.IGNORECASE).strip(" .,;:")
            if quote:
                add_if_new(
                    SlotId.PROJECT_GOAL,
                    "confirmed",
                    f"{prefix}: {quote}",
                    quote,
                    m.start(),
                    m.start() + len(quote),
                )
                break

    # 1b. Vague project goal
    if not any(p.slot == SlotId.PROJECT_GOAL for p in proposals):
        for pat in _VAGUE_GOAL_PATTERNS:
            m = pat.search(text)
            if m:
                add_if_new(
                    SlotId.PROJECT_GOAL,
                    "unclear",
                    f"Vague goal: {m.group(0)}",
                    m.group(0),
                    m.start(),
                    m.end(),
                )
                break

    # 2. Deliverables & scope
    for pat in _SCOPE_PATTERNS:
        for m in pat.finditer(text):
            quote = _clean_summary_text(m.group(0))
            if re.search(r"\b(?:day|days|week|weeks|month|months|hour|hours)\b", quote, re.IGNORECASE):
                continue
            add_if_new(
                SlotId.DELIVERABLES_SCOPE,
                "confirmed",
                f"Scope: {quote}",
                quote,
                m.start(),
                m.end(),
            )

    # 3. Features & specifications
    for pat, label in _FEATURE_PATTERNS:
        for m in pat.finditer(text):
            quote = _clean_summary_text(m.group(0))
            add_if_new(
                SlotId.FEATURES_SPECS,
                "confirmed",
                f"{label}: {quote}",
                quote,
                m.start(),
                m.end(),
            )

    # 4. Concrete dates & durations
    for pat in _DATE_PATTERNS:
        for m in pat.finditer(text):
            quote = _clean_summary_text(m.group(0))
            if re.search(r"\b(?:second|seconds|sec|min|mins|minute|minutes)\b", quote, re.IGNORECASE):
                continue
            add_if_new(
                SlotId.DATES_DEADLINES,
                "confirmed",
                f"Target timeline: {quote}",
                quote,
                m.start(),
                m.end(),
            )

    # 5. Responsibilities
    for pat in _RESPONSIBILITY_PATTERNS:
        for m in pat.finditer(text):
            quote = _clean_summary_text(m.group(0))
            add_if_new(
                SlotId.RESPONSIBILITIES,
                "confirmed",
                f"Responsibility: {quote}",
                quote,
                m.start(),
                m.end(),
            )

    # 6. Budget & platform constraints
    for pat in _BUDGET_PATTERNS:
        for m in pat.finditer(text):
            quote = _clean_summary_text(m.group(0))
            add_if_new(
                SlotId.CONSTRAINTS_BUDGET,
                "confirmed",
                f"Budget: {quote}",
                quote,
                m.start(),
                m.end(),
            )

    for pat in _PLATFORM_CONSTRAINT_PATTERNS:
        for m in pat.finditer(text):
            quote = _clean_summary_text(m.group(0))
            add_if_new(
                SlotId.CONSTRAINTS_BUDGET,
                "confirmed",
                f"Platform/constraint: {quote}",
                quote,
                m.start(),
                m.end(),
            )

    # 7. Definition of done
    for pat in _DOD_PATTERNS:
        for m in pat.finditer(text):
            quote = _clean_summary_text(m.group(0))
            add_if_new(
                SlotId.DEFINITION_OF_DONE,
                "confirmed",
                f"Acceptance / revisions: {quote}",
                quote,
                m.start(),
                m.end(),
            )

    # 8. Vague words across the entire message (English + Hinglish)
    for term, start, end, orig_substr in find_vague_spans(text):
        slot, summary = _classify_vague_slot(term)
        already_covered = any(
            start >= cs and end <= ce and cslot == slot for cs, ce, cslot in claimed_spans
        )
        if already_covered:
            continue
        add_if_new(slot, "unclear", summary, orig_substr, start, end)

    return proposals
