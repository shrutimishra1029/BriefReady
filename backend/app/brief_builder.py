from __future__ import annotations

import re

from .models import (
    SLOT_METADATA,
    SLOT_ORDER,
    BriefField,
    ChecklistItem,
    ClientQuestion,
    ItemStatus,
    ReadinessSummary,
    SlotId,
    SlotReview,
    ValidatedItem,
)

TO_BE_CONFIRMED = "To be confirmed"

_ORDERING_OR_ECOMMERCE_RE = re.compile(
    r"\b(online ordering|e-?commerce|checkout|shopping cart|cart|order online|sell online|shop online|subscriptions?)\b",
    re.IGNORECASE,
)
_PAYMENT_MENTION_RE = re.compile(
    r"\b(upi|card|credit card|debit card|cash on delivery|cod|razorpay|stripe|paypal|paytm|gpay|payment gateway|bank transfer|invoice)\b",
    re.IGNORECASE,
)
_CONTENT_MENTION_RE = re.compile(
    r"\b(text|copy|content|write|photos?|images?|pictures?|product photos?|videos?|footage|script|assets?)\b",
    re.IGNORECASE,
)
_HOSTING_DOMAIN_RE = re.compile(
    r"\b(hosting|domain|server|deploy|deployment|vercel|netlify|shopify|wordpress)\b",
    re.IGNORECASE,
)


def _missing_description(slot: SlotId) -> tuple[str, bool]:
    """Return `(summary, is_blocker)` for an empty decision slot."""
    mapping: dict[SlotId, tuple[str, bool]] = {
        SlotId.PROJECT_GOAL: ("No clear project goal or output type specified.", True),
        SlotId.DELIVERABLES_SCOPE: ("No concrete deliverables count or scope list stated.", True),
        SlotId.FEATURES_SPECS: ("No specific features, functions, or technical formats listed.", False),
        SlotId.DATES_DEADLINES: ("No target date, deadline, or duration mentioned.", True),
        SlotId.RESPONSIBILITIES: (
            "No clarity on who provides text, images, brand assets, or hosting.",
            True,
        ),
        SlotId.CONSTRAINTS_BUDGET: ("No budget range, platform, or technical constraints stated.", False),
        SlotId.DEFINITION_OF_DONE: (
            "No definition of done, revision limit, or final approval rule stated.",
            False,
        ),
    }
    return mapping[slot]


def _detect_missing_items(
    original_text: str,
    validated_items: list[ValidatedItem],
) -> list[ValidatedItem]:
    """
    Deterministic gap detection across the 7 fixed slots plus high-impact sub-gaps
    (e.g., content ownership when only logo is mentioned; payment method when online
    ordering is requested without payment details).
    """
    by_slot: dict[SlotId, list[ValidatedItem]] = {slot: [] for slot in SLOT_ORDER}
    for item in validated_items:
        by_slot[item.slot].append(item)

    missing_items: list[ValidatedItem] = []
    counter = 1

    for slot in SLOT_ORDER:
        slot_items = by_slot[slot]
        if not slot_items:
            summary, is_blocker = _missing_description(slot)
            missing_items.append(
                ValidatedItem(
                    id=f"missing-{counter}",
                    slot=slot,
                    status=ItemStatus.MISSING,
                    summary=summary,
                    quote=None,
                    start=None,
                    end=None,
                    rule_notes=["Blank rule: no verified evidence found for this slot."],
                    is_blocker=is_blocker,
                )
            )
            counter += 1
            continue

        # Sub-gap 1: Responsibilities mentioned (e.g. "I will send my logo") but text/photos ownership is unstated
        if slot == SlotId.RESPONSIBILITIES:
            resp_quotes = " ".join(i.quote or "" for i in slot_items)
            if not _CONTENT_MENTION_RE.search(resp_quotes) and not _CONTENT_MENTION_RE.search(original_text):
                missing_items.append(
                    ValidatedItem(
                        id=f"missing-{counter}",
                        slot=SlotId.RESPONSIBILITIES,
                        status=ItemStatus.MISSING,
                        summary="Who provides the text and photos (not stated alongside brand assets).",
                        quote=None,
                        start=None,
                        end=None,
                        rule_notes=["Blank rule: content ownership (text/photos) is unstated."],
                        is_blocker=True,
                    )
                )
                counter += 1

        # Sub-gap 2: Online ordering / checkout mentioned without payment method or order management
        if slot == SlotId.FEATURES_SPECS:
            feature_text = " ".join(f"{i.summary} {i.quote or ''}" for i in slot_items)
            if _ORDERING_OR_ECOMMERCE_RE.search(feature_text) and not _PAYMENT_MENTION_RE.search(original_text):
                missing_items.append(
                    ValidatedItem(
                        id=f"missing-{counter}",
                        slot=SlotId.FEATURES_SPECS,
                        status=ItemStatus.MISSING,
                        summary="Payment method and order management for online ordering (e.g. UPI, card, cash on delivery).",
                        quote=None,
                        start=None,
                        end=None,
                        rule_notes=["Blank rule: ordering/checkout requested without payment or fulfillment details."],
                        is_blocker=True,
                    )
                )
                counter += 1

    return missing_items


def _compute_readiness(
    all_items: list[ValidatedItem],
    by_slot: dict[SlotId, list[ValidatedItem]],
) -> ReadinessSummary:
    confirmed_count = sum(1 for i in all_items if i.status == ItemStatus.CONFIRMED)
    unclear_count = sum(1 for i in all_items if i.status == ItemStatus.UNCLEAR)
    missing_count = sum(1 for i in all_items if i.status == ItemStatus.MISSING)

    blockers: list[str] = []

    def has_confirmed(slot: SlotId) -> bool:
        return any(i.status == ItemStatus.CONFIRMED for i in by_slot[slot])

    def has_missing_blocker(slot: SlotId) -> bool:
        return any(i.status == ItemStatus.MISSING and i.is_blocker for i in by_slot[slot])

    if not has_confirmed(SlotId.PROJECT_GOAL):
        blockers.append("project goal")

    if not has_confirmed(SlotId.DELIVERABLES_SCOPE):
        blockers.append("scope / deliverables count")

    if not has_confirmed(SlotId.DATES_DEADLINES):
        blockers.append("deadline")

    if not has_confirmed(SlotId.RESPONSIBILITIES) or has_missing_blocker(SlotId.RESPONSIBILITIES):
        blockers.append("content ownership")

    if has_missing_blocker(SlotId.FEATURES_SPECS):
        blockers.append("payment & order flow")

    if len(blockers) >= 2 or not has_confirmed(SlotId.PROJECT_GOAL) or not has_confirmed(SlotId.DELIVERABLES_SCOPE):
        badge = "Not ready to quote"
    elif len(blockers) == 1 or unclear_count > 0 or missing_count >= 2:
        badge = "Needs clarification"
    else:
        badge = "Ready for kickoff"

    blocker_text = (
        f" ({len(blockers)} blocker{'s' if len(blockers) != 1 else ''}: {', '.join(blockers)})"
        if blockers
        else " (no blockers remaining)"
    )
    summary_line = (
        f"{confirmed_count} confirmed, {unclear_count} unclear, {missing_count} missing — "
        f"{badge}{blocker_text}."
    )

    return ReadinessSummary(
        confirmed_count=confirmed_count,
        unclear_count=unclear_count,
        missing_count=missing_count,
        badge=badge,
        blockers=blockers,
        summary_line=summary_line,
    )


def _build_brief_and_checklist(
    by_slot: dict[SlotId, list[ValidatedItem]],
) -> tuple[list[BriefField], list[ChecklistItem]]:
    """
    Rule 4 (Blank rule):
    Build the editable brief and deliverables checklist strictly from verified
    CONFIRMED items. Any slot without confirmed evidence prints 'To be confirmed'.
    The AI never writes the brief or checklist.
    """
    brief_fields: list[BriefField] = []
    checklist: list[ChecklistItem] = []
    check_idx = 1

    for slot in SLOT_ORDER:
        meta = SLOT_METADATA[slot]
        confirmed_items = [i for i in by_slot[slot] if i.status == ItemStatus.CONFIRMED]
        if confirmed_items:
            combined = "; ".join(item.summary for item in confirmed_items)
            brief_fields.append(
                BriefField(
                    slot=slot,
                    label=meta["brief_label"],
                    value=combined,
                    is_confirmed=True,
                    source_item_ids=[i.id for i in confirmed_items],
                )
            )
        else:
            brief_fields.append(
                BriefField(
                    slot=slot,
                    label=meta["brief_label"],
                    value=TO_BE_CONFIRMED,
                    is_confirmed=False,
                    source_item_ids=[],
                )
            )

    # Checklist includes concrete confirmed outputs, scope, features, responsibilities, and handover items
    checklist_slots = [
        SlotId.PROJECT_GOAL,
        SlotId.DELIVERABLES_SCOPE,
        SlotId.FEATURES_SPECS,
        SlotId.RESPONSIBILITIES,
        SlotId.CONSTRAINTS_BUDGET,
        SlotId.DEFINITION_OF_DONE,
    ]
    for slot in checklist_slots:
        for item in by_slot[slot]:
            if item.status == ItemStatus.CONFIRMED:
                checklist.append(
                    ChecklistItem(
                        id=f"chk-{check_idx}",
                        text=item.summary,
                        slot=slot,
                        checked=False,
                        is_placeholder=False,
                        source_item_id=item.id,
                    )
                )
                check_idx += 1

    if not checklist:
        checklist.append(
            ChecklistItem(
                id="chk-1",
                text=f"Confirm core deliverables and scope — {TO_BE_CONFIRMED}",
                slot=SlotId.DELIVERABLES_SCOPE,
                checked=False,
                is_placeholder=True,
                source_item_id=None,
            )
        )

    return brief_fields, checklist


def _build_prioritised_questions(
    by_slot: dict[SlotId, list[ValidatedItem]],
    original_text: str,
) -> list[ClientQuestion]:
    """
    Generate a short, prioritised list of client questions (blockers first,
    then kickoff clarifications), merged where gaps overlap, strictly capped at 6.
    """
    blockers: list[ClientQuestion] = []
    kickoff: list[ClientQuestion] = []

    def slot_items(slot: SlotId, status: ItemStatus) -> list[ValidatedItem]:
        return [i for i in by_slot[slot] if i.status == status]

    def has_confirmed(slot: SlotId) -> bool:
        return bool(slot_items(slot, ItemStatus.CONFIRMED))

    # --- BLOCKER QUESTIONS (ask before quoting) ---

    # 1. Project goal missing or unclear
    if not has_confirmed(SlotId.PROJECT_GOAL):
        unclear_goal = slot_items(SlotId.PROJECT_GOAL, ItemStatus.UNCLEAR)
        if unclear_goal:
            q_quote = unclear_goal[0].quote
            blockers.append(
                ClientQuestion(
                    id="",
                    priority="blocker",
                    slot=SlotId.PROJECT_GOAL,
                    question=f'You mentioned "{q_quote}" — what exact deliverable do you need built (e.g. website, mobile app, logo, or video)?',
                    reason=f'Project goal is unclear ("{q_quote}").',
                )
            )
        else:
            blockers.append(
                ClientQuestion(
                    id="",
                    priority="blocker",
                    slot=SlotId.PROJECT_GOAL,
                    question="What is the main deliverable and primary goal of this project?",
                    reason="Project goal and type are missing.",
                )
            )

    # 2. Scope / deliverables count missing or unclear
    if not has_confirmed(SlotId.DELIVERABLES_SCOPE):
        unclear_scope = slot_items(SlotId.DELIVERABLES_SCOPE, ItemStatus.UNCLEAR)
        if unclear_scope:
            q_quote = unclear_scope[0].quote
            blockers.append(
                ClientQuestion(
                    id="",
                    priority="blocker",
                    slot=SlotId.DELIVERABLES_SCOPE,
                    question=f'When you say "{q_quote}", how many specific pages, screens, concepts, or deliverables should be included?',
                    reason=f'Deliverables scope is unclear ("{q_quote}").',
                )
            )
        else:
            blockers.append(
                ClientQuestion(
                    id="",
                    priority="blocker",
                    slot=SlotId.DELIVERABLES_SCOPE,
                    question="How many pages, screens, or deliverables do you need included in this scope?",
                    reason="Deliverables count / scope list is missing.",
                )
            )

    # 3. Deadline missing or vague
    if not has_confirmed(SlotId.DATES_DEADLINES):
        unclear_dates = slot_items(SlotId.DATES_DEADLINES, ItemStatus.UNCLEAR)
        if unclear_dates:
            q_quote = unclear_dates[0].quote
            blockers.append(
                ClientQuestion(
                    id="",
                    priority="blocker",
                    slot=SlotId.DATES_DEADLINES,
                    question=f'By what exact date do you need this live or delivered (you mentioned "{q_quote}")?',
                    reason=f'Timeline is vague ("{q_quote}").',
                )
            )
        else:
            blockers.append(
                ClientQuestion(
                    id="",
                    priority="blocker",
                    slot=SlotId.DATES_DEADLINES,
                    question="By what target date do you need the finished project delivered?",
                    reason="No deadline or duration was stated.",
                )
            )

    # 4. Content ownership / responsibilities missing or partial
    missing_resp = slot_items(SlotId.RESPONSIBILITIES, ItemStatus.MISSING)
    if missing_resp:
        confirmed_resp = slot_items(SlotId.RESPONSIBILITIES, ItemStatus.CONFIRMED)
        if confirmed_resp:
            blockers.append(
                ClientQuestion(
                    id="",
                    priority="blocker",
                    slot=SlotId.RESPONSIBILITIES,
                    question="Will you also provide the text and photos/assets, or should I write and source them?",
                    reason="Brand asset mentioned, but copy and image ownership is unstated.",
                )
            )
        else:
            blockers.append(
                ClientQuestion(
                    id="",
                    priority="blocker",
                    slot=SlotId.RESPONSIBILITIES,
                    question="Will you supply the text, images, brand files, and hosting/domain, or should I handle those?",
                    reason="Content and asset responsibilities are missing.",
                )
            )

    # 5. Payment & order flow sub-gap when online ordering is requested
    missing_feature_blockers = [
        i for i in slot_items(SlotId.FEATURES_SPECS, ItemStatus.MISSING) if i.is_blocker
    ]
    if missing_feature_blockers:
        blockers.append(
            ClientQuestion(
                id="",
                priority="blocker",
                slot=SlotId.FEATURES_SPECS,
                question="For online ordering, how will customers pay (UPI, card, cash on delivery) and who will manage incoming orders?",
                reason="Online ordering requested without payment or order-handling details.",
            )
        )

    # --- KICKOFF CLARIFICATION QUESTIONS ---

    # 6. Unclear style/feature adjectives (merged into one question)
    unclear_features = slot_items(SlotId.FEATURES_SPECS, ItemStatus.UNCLEAR)
    if unclear_features:
        terms = []
        for item in unclear_features:
            if item.vague_terms_found:
                terms.extend(item.vague_terms_found)
            elif item.quote:
                terms.append(item.quote)
        unique_terms = list(dict.fromkeys(terms))[:3]
        quoted_terms = ", ".join(f'"{t}"' for t in unique_terms)
        kickoff.append(
            ClientQuestion(
                id="",
                priority="kickoff",
                slot=SlotId.FEATURES_SPECS,
                question=f"Could you share 2 or 3 examples you like, so I understand what {quoted_terms} means to you?",
                reason=f"Subjective style/feature wording ({quoted_terms}).",
            )
        )
    elif slot_items(SlotId.FEATURES_SPECS, ItemStatus.MISSING) and not missing_feature_blockers:
        kickoff.append(
            ClientQuestion(
                id="",
                priority="kickoff",
                slot=SlotId.FEATURES_SPECS,
                question="Are there specific features, integrations, or output file formats (e.g. contact form, SVG/PNG, 1080p) you need?",
                reason="No concrete features or specifications listed.",
            )
        )

    # 7. Definition of done & revisions
    if not has_confirmed(SlotId.DEFINITION_OF_DONE):
        unclear_dod = slot_items(SlotId.DEFINITION_OF_DONE, ItemStatus.UNCLEAR)
        if unclear_dod:
            kickoff.append(
                ClientQuestion(
                    id="",
                    priority="kickoff",
                    slot=SlotId.DEFINITION_OF_DONE,
                    question=f'How many rounds of revisions should be included (you mentioned "{unclear_dod[0].quote}"), and who signs off on the final delivery?',
                    reason="Revision count or sign-off criteria are unclear.",
                )
            )
        else:
            kickoff.append(
                ClientQuestion(
                    id="",
                    priority="kickoff",
                    slot=SlotId.DEFINITION_OF_DONE,
                    question="How many rounds of changes should be included, and who approves the final version?",
                    reason="No definition of done or revision limit mentioned.",
                )
            )

    # 8. Budget & constraints
    if not has_confirmed(SlotId.CONSTRAINTS_BUDGET):
        unclear_budget = slot_items(SlotId.CONSTRAINTS_BUDGET, ItemStatus.UNCLEAR)
        if unclear_budget:
            kickoff.append(
                ClientQuestion(
                    id="",
                    priority="kickoff",
                    slot=SlotId.CONSTRAINTS_BUDGET,
                    question=f'You mentioned "{unclear_budget[0].quote}" — do you have a specific budget range or platform requirement in mind?',
                    reason=f'Budget/constraint wording is vague ("{unclear_budget[0].quote}").',
                )
            )
        else:
            kickoff.append(
                ClientQuestion(
                    id="",
                    priority="kickoff",
                    slot=SlotId.CONSTRAINTS_BUDGET,
                    question="Do you have a budget range or any platform/brand constraints I should plan around?",
                    reason="No budget or platform constraints stated.",
                )
            )

    # Merge and strictly cap at 6 questions (blockers first, then kickoff)
    combined = (blockers + kickoff)[:6]
    numbered: list[ClientQuestion] = []
    for idx, q in enumerate(combined, start=1):
        numbered.append(
            ClientQuestion(
                id=f"q-{idx}",
                priority=q.priority,
                slot=q.slot,
                question=q.question,
                reason=q.reason,
            )
        )
    return numbered


def assemble_review(
    original_text: str,
    validated_items: list[ValidatedItem],
) -> tuple[
    list[SlotReview],
    list[ValidatedItem],
    ReadinessSummary,
    list[BriefField],
    list[ChecklistItem],
    list[ClientQuestion],
]:
    """Assemble the complete 7-slot review, readiness badge, brief, checklist, and questions in code."""
    missing_items = _detect_missing_items(original_text, validated_items)
    all_items = validated_items + missing_items

    by_slot: dict[SlotId, list[ValidatedItem]] = {slot: [] for slot in SLOT_ORDER}
    for item in all_items:
        by_slot[item.slot].append(item)

    slots: list[SlotReview] = []
    for slot in SLOT_ORDER:
        meta = SLOT_METADATA[slot]
        s_items = by_slot[slot]
        # Order within slot: confirmed -> unclear -> missing
        rank = {ItemStatus.CONFIRMED: 0, ItemStatus.UNCLEAR: 1, ItemStatus.MISSING: 2}
        s_items.sort(key=lambda x: (rank[x.status], x.start if x.start is not None else 999999))
        slots.append(
            SlotReview(
                slot=slot,
                order=int(meta["order"]),
                title=meta["title"],
                hint=meta["hint"],
                items=s_items,
                confirmed_count=sum(1 for i in s_items if i.status == ItemStatus.CONFIRMED),
                unclear_count=sum(1 for i in s_items if i.status == ItemStatus.UNCLEAR),
                missing_count=sum(1 for i in s_items if i.status == ItemStatus.MISSING),
            )
        )

    readiness = _compute_readiness(all_items, by_slot)
    brief_fields, checklist = _build_brief_and_checklist(by_slot)
    questions = _build_prioritised_questions(by_slot, original_text)

    return slots, all_items, readiness, brief_fields, checklist, questions
