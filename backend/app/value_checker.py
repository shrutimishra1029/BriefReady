from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

import dateparser

from .models import SlotId

# Concrete relative durations or calendar milestones
_DURATION_PATTERN = re.compile(
    r"\b(?:in|within|next|over|for|about|around)?\s*"
    r"(\d+|one|two|three|four|five|six|seven|eight|nine|ten|twelve|fifteen|thirty)\s*"
    r"(day|days|week|weeks|month|months|hour|hours|hr|hrs)\b",
    re.IGNORECASE,
)

_EXPLICIT_DATE_PATTERN = re.compile(
    r"(?:\b(?:\d{1,2}(?:st|nd|rd|th)?\s+(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
    r"|(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+\d{1,2}(?:st|nd|rd|th)?"
    r"|\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?"
    r"|\d{4}-\d{2}-\d{2}"
    r"|(?:this|next)\s+(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|week|month|weekend)"
    r"|(?:by\s+)?(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)"
    r"|tomorrow|day after tomorrow|end of (?:this |the )?(?:week|month)|eod|eow|eom"
    r"|q[1-4]\s*\d{4}?)\b)",
    re.IGNORECASE,
)

# Concrete counts (e.g. "5-page", "3 logo concepts", "4 screens", "two videos")
_COUNT_PATTERN = re.compile(
    r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|single|pair|couple)\b",
    re.IGNORECASE,
)

# Concrete monetary values (INR, USD, EUR, GBP, k-shorthand, lakh/thousand)
_MONEY_PATTERN = re.compile(
    r"(?:₹|rs\.?|inr|\$|usd|€|eur|£|gbp)\s*\d[\d,]*(?:\.\d+)?(?:\s*(?:k|lakh|lakhs|lac|thousand))?"
    r"|\b\d[\d,]*(?:\.\d+)?\s*(?:k|inr|rs\.?|rupees|usd|dollars|eur|euros|gbp|pounds|lakh|lakhs)\b"
    r"|\b\d{4,7}\b",
    re.IGNORECASE,
)

_BUDGET_HINT_PATTERN = re.compile(
    r"\b(budget|price|pricing|cost|rate|fee|pay|payment|affordable|cheap|sasta|reasonable|nominal|rupees|inr|usd|dollars)\b",
    re.IGNORECASE,
)

_REVISION_HINT_PATTERN = re.compile(
    r"\b(revision|revisions|round|rounds|change|changes|edit|edits|iteration|iterations)\b",
    re.IGNORECASE,
)

_CONCRETE_PLATFORM_OR_RULE_PATTERN = re.compile(
    r"\b(shopify|wordpress|webflow|wix|react|next\.?js|flutter|figma|canva|premiere|after effects|"
    r"instagram|youtube|whatsapp|razorpay|stripe|upi|ios|android|mobile|desktop|wcag|seo|"
    r"brand guidelines|brand colors|dark mode|light mode|hindi|english|pdf|svg|png|mp4|1080p|4k)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ValueCheckResult:
    passed: bool
    parsed_value: Optional[str] = None
    reason: Optional[str] = None


def check_date_or_duration(quote: str) -> ValueCheckResult:
    """Verify a dates_deadlines quote carries a real date, weekday, or duration."""
    if not quote:
        return ValueCheckResult(False, None, "Empty deadline quote.")

    dur_match = _DURATION_PATTERN.search(quote)
    if dur_match:
        return ValueCheckResult(True, f"Duration: {dur_match.group(0).strip()}")

    explicit_match = _EXPLICIT_DATE_PATTERN.search(quote)
    if explicit_match:
        matched_phrase = explicit_match.group(0).strip()
        parsed = dateparser.parse(
            matched_phrase,
            settings={"PREFER_DATES_FROM": "future"},
        )
        if parsed:
            return ValueCheckResult(True, f"Date: {parsed.strftime('%d %b %Y')}")
        return ValueCheckResult(True, f"Milestone: {matched_phrase}")

    # Fallback: try dateparser directly on cleaned phrase (strip leading 'by', 'before', 'until')
    cleaned = re.sub(r"^\s*(?:by|before|until|till|on|around)\s+", "", quote.strip(), flags=re.IGNORECASE)
    # Guard against dateparser falsely parsing single ambiguous words like "now" or "soon"
    if len(cleaned) >= 4 and not re.fullmatch(r"(?:now|soon|today|asap|quickly|fast|jaldi|urgent)", cleaned, re.IGNORECASE):
        parsed = dateparser.parse(
            cleaned,
            settings={
                "PREFER_DATES_FROM": "future",
                "STRICT_PARSING": False,
                "REQUIRE_PARTS": ["day"],
            },
        )
        if parsed:
            return ValueCheckResult(True, f"Date: {parsed.strftime('%d %b %Y')}")

    return ValueCheckResult(
        False,
        None,
        "No concrete date, weekday, or duration found (Value rule).",
    )


def check_value_rule(slot: SlotId, quote: str, summary: str = "") -> ValueCheckResult:
    """
    Rule 3 (Value rule):
    Dates, durations, counts, and budgets must carry a concrete value to stay Confirmed.
    """
    if slot == SlotId.DATES_DEADLINES:
        return check_date_or_duration(quote)

    if slot == SlotId.DELIVERABLES_SCOPE:
        count_match = _COUNT_PATTERN.search(quote)
        if count_match:
            return ValueCheckResult(True, f"Count: {count_match.group(0)}")
        # Allow explicit enumerated list of deliverables (e.g., "Home, About, Contact")
        parts = [p.strip() for p in re.split(r",|\band\b|\+|/", quote) if len(p.strip()) >= 2]
        if len(parts) >= 2:
            return ValueCheckResult(True, f"List ({len(parts)} items)")
        return ValueCheckResult(
            False,
            None,
            "Deliverables/scope needs a concrete count or explicit list of items (Value rule).",
        )

    if slot == SlotId.CONSTRAINTS_BUDGET:
        combined = f"{quote} {summary}"
        money_match = _MONEY_PATTERN.search(quote)
        if money_match:
            return ValueCheckResult(True, f"Budget: {money_match.group(0).strip()}")
        if _BUDGET_HINT_PATTERN.search(combined):
            return ValueCheckResult(
                False,
                None,
                "Budget mentioned without a concrete amount or range (Value rule).",
            )
        if _CONCRETE_PLATFORM_OR_RULE_PATTERN.search(quote):
            return ValueCheckResult(True, f"Constraint: {quote.strip()}")
        # Other concrete non-budget constraints pass unless vague-word rule catches them
        return ValueCheckResult(True, None)

    if slot == SlotId.DEFINITION_OF_DONE:
        if _REVISION_HINT_PATTERN.search(quote):
            count_match = _COUNT_PATTERN.search(quote)
            if count_match:
                return ValueCheckResult(True, f"Revisions: {count_match.group(0)}")
            return ValueCheckResult(
                False,
                None,
                "Revisions mentioned without a specific number of rounds (Value rule).",
            )
        return ValueCheckResult(True, None)

    return ValueCheckResult(True, None)
