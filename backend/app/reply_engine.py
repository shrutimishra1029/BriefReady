from __future__ import annotations

from typing import Optional

from .brief_builder import TO_BE_CONFIRMED, assemble_review
from .conflict_detector import detect_conflicts
from .models import (
    BriefField,
    BriefFieldDiff,
    ItemStatus,
    ProjectProfileId,
    RawProposedItem,
    ReplyDiffSummary,
    ReviewResponse,
    SlotId,
    ThreadMessage,
    ThreadMessageInput,
)
from .offline_extractor import extract_offline_proposals
from .profiles import PROFILES, suggest_profile
from .thread_parser import build_thread_context
from .validator import validate_proposed_items


def build_review_response_sync(
    *,
    raw_message: str = "",
    explicit_messages: Optional[list[ThreadMessageInput]] = None,
    profile: ProjectProfileId = ProjectProfileId.AUTO,
    proposals_override: Optional[list[RawProposedItem]] = None,
    mode: str = "limited_offline",
    provider_used: Optional[str] = None,
    mode_notice: str = "",
) -> ReviewResponse:
    """Synchronous deterministic pipeline used by offline mode, reply engine, and live benchmark."""
    combined_text, structured_msgs = build_thread_context(
        raw_message=raw_message,
        explicit_messages=explicit_messages,
    )
    proposals = (
        proposals_override
        if proposals_override is not None
        else extract_offline_proposals(combined_text, messages=structured_msgs)
    )
    validated_items, audit = validate_proposed_items(
        combined_text,
        proposals,
        messages=structured_msgs,
    )
    conflicts = detect_conflicts(combined_text, validated_items, structured_msgs)
    audit.conflicts_detected = len(conflicts)

    slots, all_items, readiness, brief_fields, checklist, questions = assemble_review(
        combined_text,
        validated_items,
        profile=profile,
        conflicts=conflicts,
    )

    suggested = suggest_profile(combined_text) if profile == ProjectProfileId.AUTO else None

    return ReviewResponse(
        original_text=combined_text,
        mode=mode,  # type: ignore[arg-type]
        mode_notice=mode_notice
        or (
            "Limited Offline Mode — deterministic code rules are verifying exact quotes, "
            "English + Hinglish vague words, dates/counts/budgets, cross-message conflicts, and missing slots."
        ),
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


def compute_reply_diff(
    before: ReviewResponse,
    after: ReviewResponse,
    user_edited_fields: Optional[dict[str, str]] = None,
) -> tuple[list[BriefField], ReplyDiffSummary]:
    """
    Compare before-reply and after-reply reviews, preserve manual freelancer edits
    where no fresh client reply quote overrides them, and build a structured
    Before -> After diff summary.
    """
    edited_map = user_edited_fields or {}
    before_by_slot = {f.slot: f for f in before.brief_fields}
    conflict_slots_after = {c.slot for c in after.conflicts}
    conflict_slots_before = {c.slot for c in before.conflicts}

    reply_items_by_slot: dict[SlotId, list[str]] = {}
    newly_added_items: list[str] = []
    for item in after.items:
        if item.source == "client_reply" and item.status == ItemStatus.CONFIRMED and item.quote:
            reply_items_by_slot.setdefault(item.slot, []).append(item.quote)
            newly_added_items.append(f'{item.summary} ("{item.quote}")')

    merged_fields: list[BriefField] = []
    field_diffs: list[BriefFieldDiff] = []

    for after_field in after.brief_fields:
        slot = after_field.slot
        before_field = before_by_slot[slot]
        slot_key = slot.value
        reply_quotes = reply_items_by_slot.get(slot, [])

        # Determine before value/provenance considering manual user edits
        user_val = edited_map.get(slot_key, "").strip()
        was_user_edited = bool(user_val) and user_val != TO_BE_CONFIRMED and user_val != before_field.value
        effective_before_val = user_val if was_user_edited else before_field.value
        effective_before_prov = "user_edited" if was_user_edited else before_field.provenance

        # Decide final field value & change_type
        if slot in conflict_slots_after and slot not in conflict_slots_before:
            final_field = after_field
            change_type = "new_conflict"
        elif reply_quotes:
            # Fresh verified client reply evidence takes precedence and is tagged client_reply
            final_field = after_field.model_copy(update={"provenance": "client_reply"})
            change_type = "resolved" if not before_field.is_confirmed else "updated"
        elif was_user_edited:
            # Preserve freelancer's manual edit with explicit User-Edited provenance
            final_field = after_field.model_copy(
                update={
                    "value": user_val,
                    "is_confirmed": False,
                    "provenance": "user_edited",
                }
            )
            change_type = "preserved_user_edit"
        else:
            final_field = after_field
            change_type = "unchanged"

        merged_fields.append(final_field)
        field_diffs.append(
            BriefFieldDiff(
                slot=slot,
                label=after_field.label,
                before_value=effective_before_val,
                after_value=final_field.value,
                before_provenance=effective_before_prov,  # type: ignore[arg-type]
                after_provenance=final_field.provenance,
                change_type=change_type,  # type: ignore[arg-type]
                reply_quotes=reply_quotes,
            )
        )

    before_blockers = set(before.readiness.blockers)
    after_blockers = set(after.readiness.blockers)
    closed_blockers = [b for b in before.readiness.blockers if b not in after_blockers]
    remaining_blockers = list(after.readiness.blockers)

    diff_summary = ReplyDiffSummary(
        before_badge=before.readiness.badge,
        after_badge=after.readiness.badge,
        confirmed_delta=after.readiness.confirmed_count - before.readiness.confirmed_count,
        unclear_delta=after.readiness.unclear_count - before.readiness.unclear_count,
        missing_delta=after.readiness.missing_count - before.readiness.missing_count,
        conflict_delta=after.readiness.conflict_count - before.readiness.conflict_count,
        closed_blockers=closed_blockers,
        remaining_blockers=remaining_blockers,
        newly_added_items=newly_added_items[:10],
        field_diffs=field_diffs,
    )
    return merged_fields, diff_summary


def ingest_client_reply_sync(
    *,
    original_text: str = "",
    existing_messages: Optional[list[ThreadMessageInput]] = None,
    reply_text: str,
    reply_sender: str = "Client Reply",
    reply_timestamp: Optional[str] = None,
    profile: ProjectProfileId = ProjectProfileId.AUTO,
    user_edited_fields: Optional[dict[str, str]] = None,
    proposals_before: Optional[list[RawProposedItem]] = None,
    proposals_after: Optional[list[RawProposedItem]] = None,
    mode: str = "limited_offline",
    provider_used: Optional[str] = None,
    mode_notice: str = "",
) -> ReviewResponse:
    """Run Stage-2 Client Reply Re-Ingestion, Provenance tagging, and Before -> After Diff."""
    before_review = build_review_response_sync(
        raw_message=original_text,
        explicit_messages=existing_messages,
        profile=profile,
        proposals_override=proposals_before,
        mode=mode,
        provider_used=provider_used,
        mode_notice=mode_notice,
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
            sender=reply_sender.strip() or "Client Reply",
            timestamp=reply_timestamp,
            text=reply_text.strip(),
            source="client_reply",
        )
    )

    after_review = build_review_response_sync(
        explicit_messages=merged_inputs,
        profile=profile,
        proposals_override=proposals_after,
        mode=mode,
        provider_used=provider_used,
        mode_notice=mode_notice,
    )

    merged_fields, diff_summary = compute_reply_diff(
        before_review,
        after_review,
        user_edited_fields=user_edited_fields,
    )

    return after_review.model_copy(
        update={
            "brief_fields": merged_fields,
            "reply_diff": diff_summary,
        }
    )
