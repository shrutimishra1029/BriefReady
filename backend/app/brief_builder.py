from __future__ import annotations

import re
from typing import Optional

from .models import (
    SLOT_METADATA,
    SLOT_ORDER,
    BriefField,
    ChecklistItem,
    ClientQuestion,
    ConflictItem,
    ItemStatus,
    ProjectProfileId,
    ProvenanceType,
    ReadinessSummary,
    SlotId,
    SlotReview,
    ValidatedItem,
)
from .profiles import ProfileSubGap, detect_profile_sub_gaps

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
    profile: ProjectProfileId = ProjectProfileId.AUTO,
) -> tuple[list[ValidatedItem], list[ProfileSubGap]]:
    """
    Deterministic gap detection across the 7 fixed slots plus high-impact sub-gaps
    and discipline-specific profile checks.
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

    # Profile-specific sub-gaps (when an explicit discipline profile is chosen)
    profile_gaps = detect_profile_sub_gaps(profile, original_text, validated_items)
    existing_empty_slots = {m.slot for m in missing_items if "Blank rule: no verified evidence" in " ".join(m.rule_notes)}
    applied_profile_gaps: list[ProfileSubGap] = []
    for pgap in profile_gaps:
        # Don't duplicate a generic empty-slot missing card with a sub-gap in the exact same slot unless it's a blocker detail
        if pgap.slot in existing_empty_slots and not pgap.is_blocker:
            continue
        missing_items.append(
            ValidatedItem(
                id=f"missing-{counter}",
                slot=pgap.slot,
                status=ItemStatus.MISSING,
                summary=pgap.summary,
                quote=None,
                start=None,
                end=None,
                rule_notes=[pgap.rule_note],
                is_blocker=pgap.is_blocker,
            )
        )
        applied_profile_gaps.append(pgap)
        counter += 1

    return missing_items, applied_profile_gaps


def _compute_readiness(
    all_items: list[ValidatedItem],
    by_slot: dict[SlotId, list[ValidatedItem]],
    conflicts: list[ConflictItem],
    profile_gaps: list[ProfileSubGap],
) -> ReadinessSummary:
    confirmed_count = sum(1 for i in all_items if i.status == ItemStatus.CONFIRMED)
    unclear_count = sum(1 for i in all_items if i.status == ItemStatus.UNCLEAR)
    missing_count = sum(1 for i in all_items if i.status == ItemStatus.MISSING)
    conflict_count = len(conflicts)

    blockers: list[str] = []

    def has_confirmed(slot: SlotId) -> bool:
        return any(i.status == ItemStatus.CONFIRMED for i in by_slot[slot])

    def has_missing_blocker(slot: SlotId) -> bool:
        return any(i.status == ItemStatus.MISSING and i.is_blocker for i in by_slot[slot])

    if conflict_count > 0:
        blockers.append(
            f"{conflict_count} conflicting requirement{'s' if conflict_count != 1 else ''}"
        )

    if not has_confirmed(SlotId.PROJECT_GOAL):
        blockers.append("project goal")

    if not has_confirmed(SlotId.DELIVERABLES_SCOPE):
        blockers.append("scope / deliverables count")

    if not has_confirmed(SlotId.DATES_DEADLINES):
        blockers.append("deadline")

    if not has_confirmed(SlotId.RESPONSIBILITIES) or has_missing_blocker(SlotId.RESPONSIBILITIES):
        blockers.append("content ownership")

    if has_missing_blocker(SlotId.FEATURES_SPECS):
        # Use profile-specific blocker labels if triggered by profile; otherwise default payment & order flow
        profile_feat_labels = [
            g.blocker_label for g in profile_gaps if g.slot == SlotId.FEATURES_SPECS and g.is_blocker
        ]
        if profile_feat_labels:
            for lbl in profile_feat_labels:
                if lbl not in blockers:
                    blockers.append(lbl)
        else:
            blockers.append("payment & order flow")

    for g in profile_gaps:
        if g.is_blocker and g.slot != SlotId.FEATURES_SPECS and g.blocker_label not in blockers:
            blockers.append(g.blocker_label)

    if (
        conflict_count > 0
        or len(blockers) >= 2
        or not has_confirmed(SlotId.PROJECT_GOAL)
        or not has_confirmed(SlotId.DELIVERABLES_SCOPE)
    ):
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
    conflict_part = f", {conflict_count} conflict{'s' if conflict_count != 1 else ''}" if conflict_count > 0 else ""
    summary_line = (
        f"{confirmed_count} confirmed, {unclear_count} unclear, {missing_count} missing{conflict_part} — "
        f"{badge}{blocker_text}."
    )

    return ReadinessSummary(
        confirmed_count=confirmed_count,
        unclear_count=unclear_count,
        missing_count=missing_count,
        conflict_count=conflict_count,
        badge=badge,  # type: ignore[arg-type]
        blockers=blockers,
        summary_line=summary_line,
    )


def _build_brief_and_checklist(
    by_slot: dict[SlotId, list[ValidatedItem]],
) -> tuple[list[BriefField], list[ChecklistItem]]:
    """
    Rule 4 (Blank rule):
    Build the editable brief and deliverables checklist strictly from verified
    CONFIRMED items with explicit provenance tags. Any slot without confirmed
    evidence prints 'To be confirmed'.
    """
    brief_fields: list[BriefField] = []
    checklist: list[ChecklistItem] = []
    check_idx = 1

    for slot in SLOT_ORDER:
        meta = SLOT_METADATA[slot]
        confirmed_items = [i for i in by_slot[slot] if i.status == ItemStatus.CONFIRMED]
        if confirmed_items:
            combined = "; ".join(item.summary for item in confirmed_items)
            has_reply = any(i.source == "client_reply" for i in confirmed_items)
            provenance: ProvenanceType = "client_reply" if has_reply else "initial_message"
            quotes = [i.quote for i in confirmed_items if i.quote]
            brief_fields.append(
                BriefField(
                    slot=slot,
                    label=meta["brief_label"],
                    value=combined,
                    is_confirmed=True,
                    source_item_ids=[i.id for i in confirmed_items],
                    provenance=provenance,
                    source_quotes=quotes,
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
                    provenance="missing",
                    source_quotes=[],
                )
            )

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
                prov: ProvenanceType = "client_reply" if item.source == "client_reply" else "initial_message"
                checklist.append(
                    ChecklistItem(
                        id=f"chk-{check_idx}",
                        text=item.summary,
                        slot=slot,
                        checked=False,
                        is_placeholder=False,
                        source_item_id=item.id,
                        provenance=prov,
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
                provenance="missing",
            )
        )

    return brief_fields, checklist


def _build_prioritised_questions(
    by_slot: dict[SlotId, list[ValidatedItem]],
    original_text: str,
    conflicts: list[ConflictItem],
    profile_gaps: list[ProfileSubGap],
) -> list[ClientQuestion]:
    """
    Generate a short, prioritised list of client questions (conflicts first, then
    blockers, then kickoff clarifications), with both Casual (WhatsApp) and
    Formal (Email) tone variants, strictly capped at 6.
    """
    blockers: list[ClientQuestion] = []
    kickoff: list[ClientQuestion] = []

    def slot_items(slot: SlotId, status: ItemStatus) -> list[ValidatedItem]:
        return [i for i in by_slot[slot] if i.status == status]

    def has_confirmed(slot: SlotId) -> bool:
        return bool(slot_items(slot, ItemStatus.CONFIRMED))

    def add_q(
        target: list[ClientQuestion],
        priority: str,
        slot: SlotId,
        casual: str,
        formal: str,
        reason: str,
        is_conflict: bool = False,
    ) -> None:
        target.append(
            ClientQuestion(
                id="",
                priority=priority,  # type: ignore[arg-type]
                slot=slot,
                question=casual,
                casual_question=casual,
                formal_question=formal,
                reason=reason,
                is_conflict=is_conflict,
            )
        )

    # 0. CONFLICT RECONCILIATION QUESTIONS (highest priority — top of blocker list)
    for c in conflicts:
        add_q(
            blockers,
            "blocker",
            c.slot,
            casual=c.casual_question or c.reconciliation_question,
            formal=c.formal_question or c.reconciliation_question,
            reason=f'Conflict detected: "{c.quote_a}" vs. "{c.quote_b}".',
            is_conflict=True,
        )

    # 1. Project goal missing or unclear
    if not has_confirmed(SlotId.PROJECT_GOAL):
        unclear_goal = slot_items(SlotId.PROJECT_GOAL, ItemStatus.UNCLEAR)
        if unclear_goal:
            q_quote = unclear_goal[0].quote
            add_q(
                blockers,
                "blocker",
                SlotId.PROJECT_GOAL,
                casual=f'You mentioned "{q_quote}" — what exact deliverable do you need built (e.g. website, app, logo, or video)?',
                formal=f'Your message references "{q_quote}". Could you specify the exact deliverable you require (e.g., website, mobile app, brand identity, or video)?',
                reason=f'Project goal is unclear ("{q_quote}").',
            )
        else:
            add_q(
                blockers,
                "blocker",
                SlotId.PROJECT_GOAL,
                casual="What is the main deliverable and goal you want out of this project?",
                formal="Could you clarify the primary deliverable and business objective for this project?",
                reason="Project goal and type are missing.",
            )

    # 2. Scope / deliverables count missing or unclear
    if not has_confirmed(SlotId.DELIVERABLES_SCOPE):
        unclear_scope = slot_items(SlotId.DELIVERABLES_SCOPE, ItemStatus.UNCLEAR)
        if unclear_scope:
            q_quote = unclear_scope[0].quote
            add_q(
                blockers,
                "blocker",
                SlotId.DELIVERABLES_SCOPE,
                casual=f'When you say "{q_quote}", how many specific pages, screens, concepts, or deliverables should be included?',
                formal=f'Regarding "{q_quote}", could you provide an exact count or list of deliverables (pages, screens, concepts, or assets) to include in scope?',
                reason=f'Deliverables scope is unclear ("{q_quote}").',
            )
        else:
            add_q(
                blockers,
                "blocker",
                SlotId.DELIVERABLES_SCOPE,
                casual="How many pages, screens, or deliverables do you need included in this scope?",
                formal="Could you confirm the exact number or itemized list of deliverables required for this project?",
                reason="Deliverables count / scope list is missing.",
            )

    # 3. Deadline missing or vague
    if not has_confirmed(SlotId.DATES_DEADLINES):
        unclear_dates = slot_items(SlotId.DATES_DEADLINES, ItemStatus.UNCLEAR)
        if unclear_dates:
            q_quote = unclear_dates[0].quote
            add_q(
                blockers,
                "blocker",
                SlotId.DATES_DEADLINES,
                casual=f'By what exact date do you need this live or delivered (you mentioned "{q_quote}")?',
                formal=f'Since your note mentions "{q_quote}", could you confirm a specific target delivery date or timeline milestone?',
                reason=f'Timeline is vague ("{q_quote}").',
            )
        else:
            add_q(
                blockers,
                "blocker",
                SlotId.DATES_DEADLINES,
                casual="By what target date do you need the finished project delivered?",
                formal="What is your target delivery or launch date for this project?",
                reason="No deadline or duration was stated.",
            )

    # 4. Profile-specific blocker questions (injected high priority when discipline profile active)
    for pgap in profile_gaps:
        if pgap.is_blocker:
            add_q(
                blockers,
                "blocker",
                pgap.slot,
                casual=pgap.casual_question,
                formal=pgap.formal_question,
                reason=pgap.reason,
            )

    # 5. Content ownership / responsibilities missing or partial
    missing_resp = slot_items(SlotId.RESPONSIBILITIES, ItemStatus.MISSING)
    profile_resp_covered = any(g.slot == SlotId.RESPONSIBILITIES and g.is_blocker for g in profile_gaps)
    if missing_resp and not profile_resp_covered:
        confirmed_resp = slot_items(SlotId.RESPONSIBILITIES, ItemStatus.CONFIRMED)
        if confirmed_resp:
            add_q(
                blockers,
                "blocker",
                SlotId.RESPONSIBILITIES,
                casual="Will you also provide the text and photos/assets, or should I write and source them?",
                formal="Could you confirm whether you will supply the written copy and imagery, or if content creation and asset sourcing should be included in the quote?",
                reason="Brand asset mentioned, but copy and image ownership is unstated.",
            )
        else:
            add_q(
                blockers,
                "blocker",
                SlotId.RESPONSIBILITIES,
                casual="Will you supply the text, images, brand files, and hosting/domain, or should I handle those?",
                formal="Please confirm who will be responsible for providing copy, visual assets, brand files, and domain/hosting setup.",
                reason="Content and asset responsibilities are missing.",
            )

    # 6. Payment & order flow sub-gap when online ordering is requested
    missing_feature_blockers = [
        i
        for i in slot_items(SlotId.FEATURES_SPECS, ItemStatus.MISSING)
        if i.is_blocker and "Payment method" in i.summary
    ]
    if missing_feature_blockers:
        add_q(
            blockers,
            "blocker",
            SlotId.FEATURES_SPECS,
            casual="For online ordering, how will customers pay (UPI, card, cash on delivery) and who will manage incoming orders?",
            formal="For the online ordering workflow, please confirm the required payment methods (e.g., UPI, card, COD) and who will manage incoming orders.",
            reason="Online ordering requested without payment or order-handling details.",
        )

    # --- KICKOFF CLARIFICATION QUESTIONS ---

    # 7. Unclear style/feature adjectives (merged into one question)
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
        add_q(
            kickoff,
            "kickoff",
            SlotId.FEATURES_SPECS,
            casual=f"Could you share 2 or 3 examples you like, so I understand what {quoted_terms} means to you?",
            formal=f"Could you share 2–3 reference links that illustrate your expectations for {quoted_terms}?",
            reason=f"Subjective style/feature wording ({quoted_terms}).",
        )
    elif slot_items(SlotId.FEATURES_SPECS, ItemStatus.MISSING) and not any(
        g.slot == SlotId.FEATURES_SPECS for g in profile_gaps
    ) and not missing_feature_blockers:
        add_q(
            kickoff,
            "kickoff",
            SlotId.FEATURES_SPECS,
            casual="Are there specific features, integrations, or output file formats (e.g. contact form, SVG/PNG, 1080p) you need?",
            formal="Please confirm any specific features, third-party integrations, or technical output formats required.",
            reason="No concrete features or specifications listed.",
        )

    # 8. Non-blocker profile questions
    for pgap in profile_gaps:
        if not pgap.is_blocker:
            add_q(
                kickoff,
                "kickoff",
                pgap.slot,
                casual=pgap.casual_question,
                formal=pgap.formal_question,
                reason=pgap.reason,
            )

    # 9. Definition of done & revisions
    if not has_confirmed(SlotId.DEFINITION_OF_DONE):
        unclear_dod = slot_items(SlotId.DEFINITION_OF_DONE, ItemStatus.UNCLEAR)
        if unclear_dod:
            add_q(
                kickoff,
                "kickoff",
                SlotId.DEFINITION_OF_DONE,
                casual=f'How many rounds of revisions should be included (you mentioned "{unclear_dod[0].quote}"), and who signs off on the final delivery?',
                formal=f'Regarding "{unclear_dod[0].quote}", could we agree on a specific number of included revision rounds and confirm the final decision-maker for sign-off?',
                reason="Revision count or sign-off criteria are unclear.",
            )
        else:
            add_q(
                kickoff,
                "kickoff",
                SlotId.DEFINITION_OF_DONE,
                casual="How many rounds of changes should be included, and who approves the final version?",
                formal="Please confirm the number of included revision rounds and who will provide final project sign-off.",
                reason="No definition of done or revision limit mentioned.",
            )

    # 10. Budget & constraints
    if not has_confirmed(SlotId.CONSTRAINTS_BUDGET):
        unclear_budget = slot_items(SlotId.CONSTRAINTS_BUDGET, ItemStatus.UNCLEAR)
        if unclear_budget:
            add_q(
                kickoff,
                "kickoff",
                SlotId.CONSTRAINTS_BUDGET,
                casual=f'You mentioned "{unclear_budget[0].quote}" — do you have a specific budget range or platform requirement in mind?',
                formal=f'You noted "{unclear_budget[0].quote}". Could you share an estimated budget range and any platform or brand constraints?',
                reason=f'Budget/constraint wording is vague ("{unclear_budget[0].quote}").',
            )
        else:
            add_q(
                kickoff,
                "kickoff",
                SlotId.CONSTRAINTS_BUDGET,
                casual="Do you have a budget range or any platform/brand constraints I should plan around?",
                formal="Could you share your target budget range and any mandatory platform, technical, or brand constraints?",
                reason="No budget or platform constraints stated.",
            )

    # Deduplicate by question text and cap at 6 (conflicts & blockers first)
    combined = (blockers + kickoff)[:6]
    numbered: list[ClientQuestion] = []
    for idx, q in enumerate(combined, start=1):
        numbered.append(
            ClientQuestion(
                id=f"q-{idx}",
                priority=q.priority,
                slot=q.slot,
                question=q.question,
                casual_question=q.casual_question,
                formal_question=q.formal_question,
                reason=q.reason,
                is_conflict=q.is_conflict,
            )
        )
    return numbered


def assemble_review(
    original_text: str,
    validated_items: list[ValidatedItem],
    profile: ProjectProfileId = ProjectProfileId.AUTO,
    conflicts: Optional[list[ConflictItem]] = None,
) -> tuple[
    list[SlotReview],
    list[ValidatedItem],
    ReadinessSummary,
    list[BriefField],
    list[ChecklistItem],
    list[ClientQuestion],
]:
    """Assemble the complete 7-slot review, readiness badge, brief, checklist, and questions in code."""
    active_conflicts = conflicts or []
    missing_items, profile_gaps = _detect_missing_items(original_text, validated_items, profile=profile)
    all_items = validated_items + missing_items

    by_slot: dict[SlotId, list[ValidatedItem]] = {slot: [] for slot in SLOT_ORDER}
    for item in all_items:
        by_slot[item.slot].append(item)

    conflicts_by_slot: dict[SlotId, int] = {slot: 0 for slot in SLOT_ORDER}
    for c in active_conflicts:
        conflicts_by_slot[c.slot] += 1

    slots: list[SlotReview] = []
    for slot in SLOT_ORDER:
        meta = SLOT_METADATA[slot]
        s_items = by_slot[slot]
        rank = {
            ItemStatus.CONFLICT: 0,
            ItemStatus.CONFIRMED: 1,
            ItemStatus.UNCLEAR: 2,
            ItemStatus.MISSING: 3,
        }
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
                conflict_count=conflicts_by_slot[slot],
            )
        )

    readiness = _compute_readiness(all_items, by_slot, active_conflicts, profile_gaps)
    brief_fields, checklist = _build_brief_and_checklist(by_slot)
    questions = _build_prioritised_questions(by_slot, original_text, active_conflicts, profile_gaps)

    return slots, all_items, readiness, brief_fields, checklist, questions
