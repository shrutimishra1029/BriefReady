from __future__ import annotations

import pytest

from app.brief_builder import TO_BE_CONFIRMED, assemble_review
from app.models import ItemStatus, RawProposedItem, SlotId
from app.offline_extractor import extract_offline_proposals
from app.validator import validate_proposed_items


def _run_pipeline(text: str, proposals: list[RawProposedItem] | None = None):
    raw = proposals if proposals is not None else extract_offline_proposals(text)
    validated, audit = validate_proposed_items(text, raw)
    slots, all_items, readiness, brief_fields, checklist, questions = assemble_review(
        text, validated
    )
    return {
        "validated": validated,
        "audit": audit,
        "slots": slots,
        "items": all_items,
        "readiness": readiness,
        "brief_fields": brief_fields,
        "checklist": checklist,
        "questions": questions,
    }


def _assert_zero_unquoted_confirmed_or_unclear(text: str, items):
    """Core Round 1 promise: NO claim without a verified real quote in the original text."""
    for item in items:
        if item.status in (ItemStatus.CONFIRMED, ItemStatus.UNCLEAR):
            assert item.quote is not None and len(item.quote) > 0
            assert item.start is not None and item.end is not None
            assert text[item.start : item.end] == item.quote


# ---------------------------------------------------------------------------
# 10 Messy Requests Benchmark Suite (from Round 1 Proposal Section 3.2 & 6.1)
# ---------------------------------------------------------------------------

def test_01_cake_shop_worked_example():
    """Proposal worked example: modern 5-page cake shop site with online ordering + logo + quickly."""
    msg = (
        "Hi, I need a modern 5-page website for my cake shop with online ordering. "
        "I will send my logo. Want it done quickly."
    )
    res = _run_pipeline(msg)
    _assert_zero_unquoted_confirmed_or_unclear(msg, res["items"])

    confirmed = [i for i in res["items"] if i.status == ItemStatus.CONFIRMED]
    unclear = [i for i in res["items"] if i.status == ItemStatus.UNCLEAR]
    missing = [i for i in res["items"] if i.status == ItemStatus.MISSING]

    assert len(confirmed) == 4
    assert len(unclear) == 2
    assert len(missing) == 4

    unclear_quotes = {i.quote.lower() for i in unclear if i.quote}
    assert "modern" in unclear_quotes
    assert "quickly" in unclear_quotes
    assert res["readiness"].badge == "Not ready to quote"
    assert len(res["questions"]) <= 6
    assert any(q.priority == "blocker" for q in res["questions"])


def test_02_hinglish_whatsapp_request():
    """Mixed Hindi-English chat with 'simple sa', 'sasta', 'jaldi', 'baad mein', 'dekh lenge'."""
    msg = (
        "Bhai ek simple sa portfolio website chahiye for my photography studio, "
        "3 pages enough hai with contact form and WhatsApp button. "
        "Budget sasta rakhna, aur thoda jaldi chahiye, baaki details baad mein dekh lenge."
    )
    res = _run_pipeline(msg)
    _assert_zero_unquoted_confirmed_or_unclear(msg, res["items"])

    unclear_terms = {t for i in res["items"] if i.status == ItemStatus.UNCLEAR for t in i.vague_terms_found}
    assert "jaldi" in unclear_terms
    assert "sasta" in unclear_terms
    assert any(t in unclear_terms for t in ("simple sa", "simple"))
    assert any(i.slot == SlotId.DELIVERABLES_SCOPE and i.status == ItemStatus.CONFIRMED for i in res["items"])
    assert res["readiness"].badge == "Not ready to quote"


def test_03_ultra_short_edge_case():
    """Edge case: 'Need a website.' must NOT invent a 5-page template."""
    msg = "Need a website."
    res = _run_pipeline(msg)
    _assert_zero_unquoted_confirmed_or_unclear(msg, res["items"])

    confirmed = [i for i in res["items"] if i.status == ItemStatus.CONFIRMED]
    assert len(confirmed) == 1
    assert confirmed[0].quote == "website"

    # Every other brief field must say "To be confirmed"
    tbc_fields = [f for f in res["brief_fields"] if f.value == TO_BE_CONFIRMED]
    assert len(tbc_fields) == 6
    assert len(res["checklist"]) == 1
    assert res["readiness"].badge == "Not ready to quote"
    assert len(res["questions"]) <= 6


def test_04_promo_video_non_web_project():
    """Non-web project: 30-second promo video with concrete date, specs, budget, and vague style."""
    msg = (
        "Hey! Looking for a 30-second promo video for our coffee brand in 1080p vertical "
        "with captions and background music. Need it by 20 January. "
        "We will share raw footage and script. Budget is ₹18,000. "
        "Looking for something trendy and catchy."
    )
    res = _run_pipeline(msg)
    _assert_zero_unquoted_confirmed_or_unclear(msg, res["items"])

    assert any(i.slot == SlotId.DATES_DEADLINES and i.status == ItemStatus.CONFIRMED for i in res["items"])
    assert any(i.slot == SlotId.CONSTRAINTS_BUDGET and i.status == ItemStatus.CONFIRMED for i in res["items"])
    unclear_quotes = {i.quote.lower() for i in res["items"] if i.status == ItemStatus.UNCLEAR and i.quote}
    assert "trendy" in unclear_quotes
    assert "catchy" in unclear_quotes


def test_05_clear_detailed_request_ready_for_kickoff():
    """Well-specified request with all 7 slots concretely filled -> Ready for kickoff."""
    msg = (
        "We need a 4-page landing website for our dental clinic built on Webflow "
        "with a contact form and booking calendar. "
        "Deadline is in 2 weeks (by 15 February). "
        "We will provide all text, clinic photos, logo, and domain hosting. "
        "Budget is ₹40,000. Includes 2 rounds of revisions and final approval by Dr. Mehta."
    )
    res = _run_pipeline(msg)
    _assert_zero_unquoted_confirmed_or_unclear(msg, res["items"])

    assert res["readiness"].unclear_count == 0
    assert res["readiness"].missing_count == 0
    assert res["readiness"].badge == "Ready for kickoff"
    assert len(res["questions"]) == 0


def test_06_vague_branding_package_all_buzzwords():
    """Buzzword-heavy message ('full package', 'something digital', 'premium', 'affordable', 'ASAP')."""
    msg = (
        "Hi, I want a full package for my new clothing brand — something digital and premium "
        "that looks aesthetic and minimal. Affordable price please, need it ASAP!"
    )
    res = _run_pipeline(msg)
    _assert_zero_unquoted_confirmed_or_unclear(msg, res["items"])

    confirmed = [i for i in res["items"] if i.status == ItemStatus.CONFIRMED]
    assert len(confirmed) == 0
    assert res["readiness"].unclear_count >= 5
    assert res["readiness"].badge == "Not ready to quote"
    assert all(f.value == TO_BE_CONFIRMED for f in res["brief_fields"])


def test_07_relative_dates_next_friday_and_two_weeks():
    """Value rule accepts relative dates like 'next Friday' and durations like 'in 2 weeks'."""
    msg = "Need 3 logo concepts in SVG + PNG by next Friday. Budget is $500. We will provide brand text and images. 2 revisions included."
    res = _run_pipeline(msg)
    _assert_zero_unquoted_confirmed_or_unclear(msg, res["items"])

    date_items = [i for i in res["items"] if i.slot == SlotId.DATES_DEADLINES]
    assert len(date_items) == 1
    assert date_items[0].status == ItemStatus.CONFIRMED
    assert "next Friday" in (date_items[0].quote or "")


def test_08_llm_hallucinated_quote_is_rejected_by_quote_rule():
    """Even if an LLM fabricates a quote not in the message, Rule 1 drops it completely."""
    msg = "Need a 3-page portfolio website for my studio."
    adversarial_llm_output = [
        RawProposedItem(
            slot=SlotId.PROJECT_GOAL,
            status="confirmed",
            summary="Portfolio website for studio",
            quote="portfolio website for my studio",
        ),
        RawProposedItem(
            slot=SlotId.DATES_DEADLINES,
            status="confirmed",
            summary="Deadline in 2 weeks",
            quote="in 2 weeks",  # HALLUCINATED — not in msg!
        ),
        RawProposedItem(
            slot=SlotId.CONSTRAINTS_BUDGET,
            status="confirmed",
            summary="Budget ₹50,000",
            quote="budget of 50,000",  # HALLUCINATED — not in msg!
        ),
    ]
    res = _run_pipeline(msg, proposals=adversarial_llm_output)
    _assert_zero_unquoted_confirmed_or_unclear(msg, res["items"])

    assert res["audit"].rejected_by_quote_rule == 2
    assert res["audit"].accepted_count == 1
    # Rejected deadline must show as Missing & "To be confirmed" in brief
    date_field = next(f for f in res["brief_fields"] if f.slot == SlotId.DATES_DEADLINES)
    assert date_field.value == TO_BE_CONFIRMED


def test_09_llm_mislabels_vague_words_and_non_concrete_values_code_overrides():
    """Code overrides LLM when LLM falsely marks 'modern', 'soon', 'affordable', 'a few revisions' as confirmed."""
    msg = (
        "Build a modern 5-page site on Shopify. Need it soon with an affordable budget "
        "and a few revisions."
    )
    overconfident_llm = [
        RawProposedItem(slot=SlotId.DELIVERABLES_SCOPE, status="confirmed", summary="5 pages", quote="5-page"),
        RawProposedItem(slot=SlotId.FEATURES_SPECS, status="confirmed", summary="Modern design", quote="modern"),
        RawProposedItem(slot=SlotId.DATES_DEADLINES, status="confirmed", summary="Soon", quote="soon"),
        RawProposedItem(slot=SlotId.CONSTRAINTS_BUDGET, status="confirmed", summary="Affordable budget", quote="affordable budget"),
        RawProposedItem(slot=SlotId.CONSTRAINTS_BUDGET, status="confirmed", summary="Shopify platform", quote="Shopify"),
        RawProposedItem(slot=SlotId.DEFINITION_OF_DONE, status="confirmed", summary="A few revisions", quote="a few revisions"),
    ]
    res = _run_pipeline(msg, proposals=overconfident_llm)
    _assert_zero_unquoted_confirmed_or_unclear(msg, res["items"])

    by_quote = {(i.quote or "").lower(): i for i in res["items"] if i.quote}
    assert by_quote["5-page"].status == ItemStatus.CONFIRMED
    assert by_quote["shopify"].status == ItemStatus.CONFIRMED
    assert by_quote["modern"].status == ItemStatus.UNCLEAR
    assert by_quote["soon"].status == ItemStatus.UNCLEAR
    assert by_quote["affordable budget"].status == ItemStatus.UNCLEAR
    assert by_quote["a few revisions"].status == ItemStatus.UNCLEAR
    assert res["audit"].downgraded_by_vague_rule >= 3


def test_10_curly_quotes_extra_whitespace_and_fuzzy_snap():
    """Normalization & fuzzy match handles curly quotes, newlines, and tiny LLM punctuation drift."""
    msg = "We want a  \u201c5-page\u201d\nportfolio   website\u2014delivered by 25 March."
    llm_proposals = [
        RawProposedItem(
            slot=SlotId.DELIVERABLES_SCOPE,
            status="confirmed",
            summary="5 pages",
            quote='"5-page"',  # straight quotes vs curly quotes in original
        ),
        RawProposedItem(
            slot=SlotId.PROJECT_GOAL,
            status="confirmed",
            summary="Portfolio website",
            quote="portfolio website",  # single space vs triple space in original
        ),
        RawProposedItem(
            slot=SlotId.DATES_DEADLINES,
            status="confirmed",
            summary="Delivered by 25 March",
            quote="delivered by 25th March",  # minor drift -> fuzzy snap to exact source span
        ),
    ]
    res = _run_pipeline(msg, proposals=llm_proposals)
    _assert_zero_unquoted_confirmed_or_unclear(msg, res["items"])

    assert res["audit"].accepted_count == 3
    assert res["audit"].rejected_by_quote_rule == 0
    date_item = next(i for i in res["validated"] if i.slot == SlotId.DATES_DEADLINES)
    assert date_item.match_type == "fuzzy"
    assert date_item.quote == "delivered by 25 March"
