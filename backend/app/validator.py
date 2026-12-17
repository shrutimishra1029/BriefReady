from __future__ import annotations

from typing import Optional

from .models import (
    ItemStatus,
    RawProposedItem,
    RejectedProposal,
    RuleAudit,
    SlotId,
    SourceOrigin,
    ThreadMessage,
    ValidatedItem,
)
from .quote_matcher import match_quote_in_text
from .thread_parser import locate_message_for_span
from .vague_words import find_vague_terms
from .value_checker import check_value_rule


def validate_proposed_items(
    original_text: str,
    proposals: list[RawProposedItem],
    messages: Optional[list[ThreadMessage]] = None,
) -> tuple[list[ValidatedItem], RuleAudit]:
    """
    Applies the deterministic code validation rules to every AI- or heuristic-proposed item:
    1. Quote rule: every Confirmed or Unclear item must tie to a verified quote in `original_text`
       with exact start/end offsets computed in code. Unverifiable quotes are rejected.
    2. Vague-word rule: if a quote contains any English or Hinglish vague word, force status to
       Unclear regardless of what the extractor proposed.
    3. Value rule: dates, durations, counts, budgets, and revision limits must carry concrete
       values to stay Confirmed; otherwise force status to Unclear.
    """
    validated: list[ValidatedItem] = []
    rejected: list[RejectedProposal] = []
    used_spans: set[tuple[int, int]] = set()
    seen_slot_spans: set[tuple[SlotId, int, int]] = set()

    downgraded_vague = 0
    downgraded_value = 0

    for idx, proposal in enumerate(proposals, start=1):
        # Rule 1: Quote rule
        match = match_quote_in_text(original_text, proposal.quote, used_spans=used_spans)
        if match is None:
            rejected.append(
                RejectedProposal(
                    slot=proposal.slot,
                    proposed_status=proposal.status,
                    summary=proposal.summary,
                    proposed_quote=proposal.quote,
                    reason="Quote rule failed: quote could not be verified in the original text.",
                )
            )
            continue

        # Deduplicate identical (slot, span) pairs
        slot_span_key = (proposal.slot, match.start, match.end)
        if slot_span_key in seen_slot_spans:
            continue
        seen_slot_spans.add(slot_span_key)
        used_spans.add((match.start, match.end))

        status = ItemStatus.CONFIRMED if proposal.status == "confirmed" else ItemStatus.UNCLEAR
        rule_notes: list[str] = []

        if match.match_type == "exact":
            rule_notes.append("Quote rule passed (exact match).")
        else:
            rule_notes.append(
                f"Quote rule passed via fuzzy snap ({int(match.similarity * 100)}% match) to exact source text."
            )

        # Rule 2: Vague-word rule (applied per claim on the verified quote)
        vague_terms = find_vague_terms(match.quote)
        if vague_terms:
            if status == ItemStatus.CONFIRMED:
                downgraded_vague += 1
                rule_notes.append(
                    f"Vague-word rule downgraded Confirmed -> Unclear (matched: {', '.join(repr(t) for t in vague_terms)})."
                )
            else:
                rule_notes.append(
                    f"Vague-word rule confirmed Unclear (matched: {', '.join(repr(t) for t in vague_terms)})."
                )
            status = ItemStatus.UNCLEAR

        # Rule 3: Value rule (for dates, counts, budgets, revisions)
        parsed_value: str | None = None
        value_check = check_value_rule(proposal.slot, match.quote, proposal.summary)
        if value_check.parsed_value:
            parsed_value = value_check.parsed_value

        if status == ItemStatus.CONFIRMED and not value_check.passed:
            status = ItemStatus.UNCLEAR
            downgraded_value += 1
            rule_notes.append(
                f"Value rule downgraded Confirmed -> Unclear: {value_check.reason}"
            )
        elif status == ItemStatus.CONFIRMED and value_check.parsed_value:
            rule_notes.append(f"Value rule passed ({value_check.parsed_value}).")

        msg_id: Optional[str] = None
        msg_label: Optional[str] = None
        source: SourceOrigin = "initial_message"
        if messages:
            owner = locate_message_for_span(messages, match.start, match.end)
            if owner:
                msg_id = owner.id
                msg_label = owner.display_label
                source = owner.source

        validated.append(
            ValidatedItem(
                id=f"item-{idx}",
                slot=proposal.slot,
                status=status,
                summary=proposal.summary.strip(),
                quote=match.quote,
                start=match.start,
                end=match.end,
                match_type=match.match_type,
                rule_notes=rule_notes,
                vague_terms_found=vague_terms,
                parsed_value=parsed_value,
                source=source,
                message_id=msg_id,
                message_label=msg_label,
            )
        )

    audit = RuleAudit(
        total_proposed=len(proposals),
        accepted_count=len(validated),
        downgraded_by_vague_rule=downgraded_vague,
        downgraded_by_value_rule=downgraded_value,
        rejected_by_quote_rule=len(rejected),
        rejected_items=rejected,
    )
    return validated, audit
