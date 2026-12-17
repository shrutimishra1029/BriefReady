from __future__ import annotations

import re
from datetime import datetime
from typing import Optional

import dateparser

from .models import (
    ConflictItem,
    ItemStatus,
    SlotId,
    ThreadMessage,
    ValidatedItem,
)
from .thread_parser import locate_message_for_span

_WORD_TO_NUM: dict[str, int] = {
    "single": 1,
    "one": 1,
    "two": 2,
    "couple": 2,
    "pair": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "fifteen": 15,
    "twenty": 20,
    "thirty": 30,
}

_UNIT_NORMALIZATION: dict[str, str] = {
    "page": "page",
    "pages": "page",
    "screen": "screen",
    "screens": "screen",
    "concept": "concept",
    "concepts": "concept",
    "logo concept": "concept",
    "logo concepts": "concept",
    "video": "video",
    "videos": "video",
    "reel": "reel",
    "reels": "reel",
    "post": "post",
    "posts": "post",
    "article": "article",
    "articles": "article",
    "slide": "slide",
    "slides": "slide",
    "banner": "banner",
    "banners": "banner",
}

_COUNT_UNIT_RE = re.compile(
    r"\b(\d+|single|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\s*[-]?\s*"
    r"(logo\s+concepts?|pages?|screens?|concepts?|videos?|reels?|posts?|articles?|slides?|banners?)\b",
    re.IGNORECASE,
)

_SINGLE_PAGE_RE = re.compile(
    r"\b(?:(?:1|one|single)\s*[-]?\s*page(?:r)?|landing\s+page\s+only|just\s+a\s+landing\s+page)\b",
    re.IGNORECASE,
)

_MULTI_MODULE_FEATURE_RE = re.compile(
    r"\b(blog|user\s+login|authentication|sign\s*up|admin\s+panel|admin\s+dashboard|dashboard|"
    r"online\s+checkout|checkout|e-?commerce|shopping\s+cart|multi-?vendor|cms|member\s+portal)\b",
    re.IGNORECASE,
)

_MONEY_EXTRACT_RE = re.compile(
    r"(?:(₹|rs\.?|inr|\$|usd|€|eur|£|gbp)\s*)?(\d[\d,]*(?:\.\d+)?)\s*(k|lakh|lakhs|lac|thousand|inr|rs\.?|rupees|usd|dollars|eur|gbp)?",
    re.IGNORECASE,
)

_RANGE_CONNECTOR_RE = re.compile(r"\d\s*(?:-|–|—|to)\s*(?:₹|rs\.?|\$|€|£)?\s*\d", re.IGNORECASE)

_DURATION_DAYS_RE = re.compile(
    r"\b(\d+|one|two|three|four|five|six|seven|ten|fifteen|thirty)\s*"
    r"(hour|hours|hr|hrs|day|days|week|weeks|month|months)\b",
    re.IGNORECASE,
)

_CLIENT_OWNS_CONTENT_RE = re.compile(
    r"\b(?:i|we|client|my\s+team)\s+(?:will|can|'ll)\s+(?:send|share|provide|supply|give|write|handle)\b"
    r".*\b(?:text|copy|content|photos?|images?|pictures?|footage|script)\b",
    re.IGNORECASE,
)

_FREELANCER_OWNS_CONTENT_RE = re.compile(
    r"\b(?:you|freelancer|agency|developer|designer)\s+(?:will|should|need\s+to|can|please)?\s*"
    r"(?:write|create|source|find|handle|provide)\b.*\b(?:text|copy|content|photos?|images?|pictures?|stock|footage|script)\b",
    re.IGNORECASE,
)

_REVISION_NUM_RE = re.compile(
    r"\b(\d+|one|two|three|four|five|unlimited)\s+(?:rounds?\s+of\s+)?(?:revisions?|changes?|edits?|iterations?)\b",
    re.IGNORECASE,
)


def _parse_word_or_int(token: str) -> Optional[int]:
    t = token.strip().lower()
    if t.isdigit():
        return int(t)
    return _WORD_TO_NUM.get(t)


def _parse_money_value(quote: str) -> Optional[tuple[str, float]]:
    """Return `(currency_family, numeric_value)` for a single budget figure; None for ranges."""
    if not quote or _RANGE_CONNECTOR_RE.search(quote):
        return None
    m = _MONEY_EXTRACT_RE.search(quote)
    if not m:
        return None
    prefix, num_str, suffix = m.group(1) or "", m.group(2), (m.group(3) or "").lower()
    if not prefix and not suffix and len(num_str.replace(",", "")) < 4:
        return None
    try:
        val = float(num_str.replace(",", ""))
    except ValueError:
        return None
    if suffix == "k" or suffix == "thousand":
        val *= 1_000
    elif suffix in ("lakh", "lakhs", "lac"):
        val *= 100_000

    combined = f"{prefix} {suffix}".lower()
    if any(c in combined for c in ("$", "usd", "dollar")):
        currency = "USD"
    elif any(c in combined for c in ("€", "eur")):
        currency = "EUR"
    elif any(c in combined for c in ("£", "gbp")):
        currency = "GBP"
    else:
        currency = "INR"
    return currency, val


def _parse_deadline_to_days_or_date(quote: str) -> tuple[Optional[datetime], Optional[int]]:
    """Return `(calendar_date, duration_in_days)` for deadline comparison."""
    dur = _DURATION_DAYS_RE.search(quote)
    if dur:
        n = _parse_word_or_int(dur.group(1))
        unit = dur.group(2).lower()
        if n is not None:
            if unit.startswith(("hour", "hr")):
                return None, max(1, round(n / 24))
            if unit.startswith("day"):
                return None, n
            if unit.startswith("week"):
                return None, n * 7
            if unit.startswith("month"):
                return None, n * 30

    cleaned = re.sub(r"^\s*(?:by|before|until|till|on|around)\s+", "", quote.strip(), flags=re.IGNORECASE)
    parsed = dateparser.parse(cleaned, settings={"PREFER_DATES_FROM": "future"})
    if parsed:
        return parsed, None
    return None, None


def _msg_info(
    messages: list[ThreadMessage],
    item: ValidatedItem,
) -> tuple[Optional[str], Optional[str]]:
    if item.message_id and item.message_label:
        return item.message_id, item.message_label
    msg = locate_message_for_span(messages, item.start, item.end)
    if msg:
        return msg.id, msg.display_label
    return None, None


def detect_conflicts(
    original_text: str,
    validated_items: list[ValidatedItem],
    messages: list[ThreadMessage],
) -> list[ConflictItem]:
    """
    Deterministic cross-message and cross-slot Conflict Detector.
    Every conflict anchors strictly to TWO verified verbatim quotes with exact offsets.
    """
    conflicts: list[ConflictItem] = []
    seen_pairs: set[tuple[str, int, int]] = set()
    counter = 1

    def add_conflict(
        conflict_type: str,
        slot: SlotId,
        title: str,
        explanation: str,
        item_a: ValidatedItem,
        item_b: ValidatedItem,
        casual_q: str,
        formal_q: str,
    ) -> None:
        nonlocal counter
        if (
            item_a.quote is None
            or item_b.quote is None
            or item_a.start is None
            or item_a.end is None
            or item_b.start is None
            or item_b.end is None
        ):
            return
        # Ensure chronological span ordering (earlier quote first)
        if item_a.start > item_b.start:
            item_a, item_b = item_b, item_a
        pair_key = (conflict_type, item_a.start, item_b.start)
        if pair_key in seen_pairs:
            return
        seen_pairs.add(pair_key)

        mid_a, mlabel_a = _msg_info(messages, item_a)
        mid_b, mlabel_b = _msg_info(messages, item_b)

        conflicts.append(
            ConflictItem(
                id=f"conflict-{counter}",
                conflict_type=conflict_type,  # type: ignore[arg-type]
                slot=slot,
                title=title,
                explanation=explanation,
                quote_a=item_a.quote,
                start_a=item_a.start,
                end_a=item_a.end,
                message_id_a=mid_a,
                message_label_a=mlabel_a,
                quote_b=item_b.quote,
                start_b=item_b.start,
                end_b=item_b.end,
                message_id_b=mid_b,
                message_label_b=mlabel_b,
                reconciliation_question=casual_q,
                casual_question=casual_q,
                formal_question=formal_q,
            )
        )
        counter += 1

    quoted_items = [
        i
        for i in validated_items
        if i.quote and i.start is not None and i.end is not None
    ]

    # 1. Scope-vs-Feature contradiction (e.g. "1-page site" + "blog / user login / checkout")
    single_page_items = [
        i
        for i in quoted_items
        if i.slot in (SlotId.DELIVERABLES_SCOPE, SlotId.PROJECT_GOAL)
        and _SINGLE_PAGE_RE.search(i.quote or "")
    ]
    multi_module_items = [
        i
        for i in quoted_items
        if i.slot == SlotId.FEATURES_SPECS
        and _MULTI_MODULE_FEATURE_RE.search(i.quote or "")
    ]
    if single_page_items and multi_module_items:
        sp = single_page_items[0]
        # Group up to first multi-module quote to anchor cleanly
        mm = multi_module_items[0]
        all_mm_quotes = ", ".join(f'"{m.quote}"' for m in multi_module_items[:3])
        add_conflict(
            conflict_type="scope_vs_features",
            slot=SlotId.DELIVERABLES_SCOPE,
            title="Single-page scope conflicts with multi-module features",
            explanation=(
                f'You asked for "{sp.quote}", which conflicts with multi-module features ({all_mm_quotes}) '
                "that normally require separate pages, backend state, and higher effort."
            ),
            item_a=sp,
            item_b=mm,
            casual_q=(
                f'Quick check on scope — you mentioned "{sp.quote}" earlier and also asked for {all_mm_quotes}. '
                "Should we expand this to a multi-page build, or keep it strictly 1 page without those modules?"
            ),
            formal_q=(
                f'To align scope before quoting: your earlier note specifies "{sp.quote}", while another part requests {all_mm_quotes}. '
                "Could you confirm whether we should scope a multi-page application with these modules, or keep a single-page deliverable?"
            ),
        )

    # 2. Conflicting deliverable counts (same unit family, different numbers)
    scope_counts: list[tuple[ValidatedItem, int, str]] = []
    for item in quoted_items:
        if item.slot != SlotId.DELIVERABLES_SCOPE:
            continue
        m = _COUNT_UNIT_RE.search(item.quote or "")
        if m:
            num = _parse_word_or_int(m.group(1))
            raw_unit = re.sub(r"\s+", " ", m.group(2).strip().lower())
            unit = _UNIT_NORMALIZATION.get(raw_unit, raw_unit.rstrip("s"))
            if num is not None:
                scope_counts.append((item, num, unit))

    for i in range(len(scope_counts)):
        for j in range(i + 1, len(scope_counts)):
            item_a, num_a, unit_a = scope_counts[i]
            item_b, num_b, unit_b = scope_counts[j]
            if unit_a == unit_b and num_a != num_b:
                add_conflict(
                    conflict_type="scope_count",
                    slot=SlotId.DELIVERABLES_SCOPE,
                    title=f"Conflicting {unit_a} counts ({num_a} vs. {num_b})",
                    explanation=(
                        f'Scope states "{item_a.quote}" in one place and "{item_b.quote}" in another — '
                        "confirm the final deliverable count before quoting."
                    ),
                    item_a=item_a,
                    item_b=item_b,
                    casual_q=(
                        f'Just confirming the final count — you mentioned "{item_a.quote}" and also "{item_b.quote}". '
                        f"Which {unit_a} count should I quote for?"
                    ),
                    formal_q=(
                        f'Could you confirm the final deliverable count? Your messages reference both "{item_a.quote}" and "{item_b.quote}".'
                    ),
                )

    # 3. Conflicting budgets (different monetary amounts in distinct claims)
    budget_entries: list[tuple[ValidatedItem, str, float]] = []
    for item in quoted_items:
        if item.slot == SlotId.CONSTRAINTS_BUDGET and item.status == ItemStatus.CONFIRMED:
            parsed = _parse_money_value(item.quote or "")
            if parsed is not None:
                budget_entries.append((item, parsed[0], parsed[1]))

    for i in range(len(budget_entries)):
        for j in range(i + 1, len(budget_entries)):
            item_a, cur_a, val_a = budget_entries[i]
            item_b, cur_b, val_b = budget_entries[j]
            if cur_a == cur_b and abs(val_a - val_b) > 0:
                add_conflict(
                    conflict_type="budget",
                    slot=SlotId.CONSTRAINTS_BUDGET,
                    title="Conflicting budget figures",
                    explanation=(
                        f'Two different budget numbers appear: "{item_a.quote}" vs. "{item_b.quote}". '
                        "Clarify which budget ceiling applies to this scope."
                    ),
                    item_a=item_a,
                    item_b=item_b,
                    casual_q=(
                        f'You mentioned two different budgets ("{item_a.quote}" and "{item_b.quote}") — '
                        "which budget cap should we plan around?"
                    ),
                    formal_q=(
                        f'Your messages reference two different budget figures ("{item_a.quote}" and "{item_b.quote}"). '
                        "Please confirm the approved budget ceiling for this project."
                    ),
                )

    # 4. Shifting / conflicting deadlines
    date_items = [
        i
        for i in quoted_items
        if i.slot == SlotId.DATES_DEADLINES and i.status == ItemStatus.CONFIRMED
    ]
    for i in range(len(date_items)):
        for j in range(i + 1, len(date_items)):
            item_a, item_b = date_items[i], date_items[j]
            # Avoid false positive when a single message writes e.g. "in 2 weeks (by 15 February)"
            same_msg = (item_a.message_id == item_b.message_id) and (len(messages) == 1)
            gap_between = original_text[item_a.end : item_b.start] if item_a.end <= item_b.start else ""
            if same_msg and "(" in gap_between and len(gap_between) <= 6:
                continue

            dt_a, dur_a = _parse_deadline_to_days_or_date(item_a.quote or "")
            dt_b, dur_b = _parse_deadline_to_days_or_date(item_b.quote or "")

            conflict_detected = False
            if dt_a and dt_b and abs((dt_a.date() - dt_b.date()).days) >= 2:
                conflict_detected = True
            elif dur_a is not None and dur_b is not None and abs(dur_a - dur_b) >= 2:
                conflict_detected = True
            elif not same_msg and (dt_a or dur_a is not None) and (dt_b or dur_b is not None):
                # Cross-message date vs. duration (check if roughly equivalent vs divergent)
                if dt_a and dur_b is not None:
                    days_a = max(0, (dt_a.date() - datetime.now().date()).days)
                    if abs(days_a - dur_b) >= 4:
                        conflict_detected = True
                elif dt_b and dur_a is not None:
                    days_b = max(0, (dt_b.date() - datetime.now().date()).days)
                    if abs(days_b - dur_a) >= 4:
                        conflict_detected = True

            if conflict_detected:
                add_conflict(
                    conflict_type="deadline",
                    slot=SlotId.DATES_DEADLINES,
                    title="Shifting / contradictory deadlines",
                    explanation=(
                        f'Timeline shifted from "{item_a.quote}" to "{item_b.quote}". '
                        "Lock in a single binding launch/delivery date before starting."
                    ),
                    item_a=item_a,
                    item_b=item_b,
                    casual_q=(
                        f'Which deadline should we lock in — "{item_a.quote}" or "{item_b.quote}"?'
                    ),
                    formal_q=(
                        f'Your messages mention two different target dates ("{item_a.quote}" and "{item_b.quote}"). '
                        "Please confirm the final delivery deadline."
                    ),
                )

    # 5. Responsibility / content ownership contradiction
    client_content = [
        i
        for i in quoted_items
        if i.slot == SlotId.RESPONSIBILITIES and _CLIENT_OWNS_CONTENT_RE.search(i.quote or "")
    ]
    freelancer_content = [
        i
        for i in quoted_items
        if i.slot == SlotId.RESPONSIBILITIES and _FREELANCER_OWNS_CONTENT_RE.search(i.quote or "")
    ]
    if client_content and freelancer_content:
        add_conflict(
            conflict_type="responsibility",
            slot=SlotId.RESPONSIBILITIES,
            title="Conflicting content ownership",
            explanation=(
                f'One message says "{client_content[0].quote}" while another says "{freelancer_content[0].quote}". '
                "Confirm who owns writing copy and sourcing photos."
            ),
            item_a=client_content[0],
            item_b=freelancer_content[0],
            casual_q=(
                f'Quick check on content — earlier you said "{client_content[0].quote}", and later "{freelancer_content[0].quote}". '
                "Should I include copywriting/photo sourcing in my quote?"
            ),
            formal_q=(
                f'Could you clarify content ownership? One message states "{client_content[0].quote}", whereas another mentions "{freelancer_content[0].quote}".'
            ),
        )

    # 6. Revision limit contradiction (e.g., "2 rounds of revisions" vs "unlimited revisions" / "5 revisions")
    rev_entries: list[tuple[ValidatedItem, str]] = []
    for item in quoted_items:
        if item.slot == SlotId.DEFINITION_OF_DONE:
            m = _REVISION_NUM_RE.search(item.quote or "")
            if m:
                raw = m.group(1).lower()
                norm = "unlimited" if raw == "unlimited" else str(_parse_word_or_int(raw) or raw)
                rev_entries.append((item, norm))

    for i in range(len(rev_entries)):
        for j in range(i + 1, len(rev_entries)):
            item_a, rev_a = rev_entries[i]
            item_b, rev_b = rev_entries[j]
            if rev_a != rev_b:
                add_conflict(
                    conflict_type="revisions",
                    slot=SlotId.DEFINITION_OF_DONE,
                    title="Conflicting revision limits",
                    explanation=(
                        f'Revisions are listed as both "{item_a.quote}" and "{item_b.quote}". '
                        "Agree on one explicit revision limit before kickoff."
                    ),
                    item_a=item_a,
                    item_b=item_b,
                    casual_q=(
                        f'On revisions — you mentioned both "{item_a.quote}" and "{item_b.quote}". '
                        "How many included rounds should we put in the brief?"
                    ),
                    formal_q=(
                        f'Your messages specify conflicting revision terms ("{item_a.quote}" vs. "{item_b.quote}"). '
                        "Please confirm the included number of revision rounds."
                    ),
                )

    return conflicts
