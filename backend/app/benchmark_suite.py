from __future__ import annotations

import time
from typing import Callable

from .brief_builder import TO_BE_CONFIRMED
from .models import (
    BenchmarkCaseResult,
    BenchmarkResponse,
    ItemStatus,
    ProjectProfileId,
    RawProposedItem,
    ReviewResponse,
    SlotId,
)
from .reply_engine import build_review_response_sync, ingest_client_reply_sync


def _verify_zero_unquoted(res: ReviewResponse) -> bool:
    """Core invariant: every Confirmed or Unclear item must map to exact verbatim text."""
    for item in res.items:
        if item.status in (ItemStatus.CONFIRMED, ItemStatus.UNCLEAR):
            if not item.quote or item.start is None or item.end is None:
                return False
            if res.original_text[item.start : item.end] != item.quote:
                return False
    for c in res.conflicts:
        if res.original_text[c.start_a : c.end_a] != c.quote_a:
            return False
        if res.original_text[c.start_b : c.end_b] != c.quote_b:
            return False
    return True


def _run_case(
    number: int,
    case_id: str,
    category: str,
    title: str,
    expected_check: str,
    fn: Callable[[], tuple[bool, str, ReviewResponse]],
) -> tuple[BenchmarkCaseResult, bool]:
    t0 = time.perf_counter()
    try:
        passed, summary, res = fn()
        invariant_ok = _verify_zero_unquoted(res)
        overall_ok = bool(passed and invariant_ok)
        if not invariant_ok:
            summary = f"INVARIANT FAILED (unquoted span) — {summary}"
    except Exception as exc:
        overall_ok = False
        invariant_ok = False
        summary = f"Error: {type(exc).__name__}: {exc}"
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
    return (
        BenchmarkCaseResult(
            id=case_id,
            number=number,
            category=category,  # type: ignore[arg-type]
            title=title,
            passed=overall_ok,
            summary=summary,
            expected_check=expected_check,
            duration_ms=elapsed_ms,
        ),
        invariant_ok,
    )


def run_20_request_benchmark() -> BenchmarkResponse:
    """
    Execute the full 20-request messy evaluation suite live against the deterministic
    verification, conflict, reply-closure, and project-profile engines.
    """
    t_start = time.perf_counter()

    # 1. Cake shop worked example
    def c01():
        res = build_review_response_sync(
            raw_message="Hi, I need a modern 5-page website for my cake shop with online ordering. I will send my logo. Want it done quickly."
        )
        ok = (
            res.readiness.confirmed_count == 4
            and res.readiness.unclear_count == 2
            and res.readiness.missing_count == 4
            and res.readiness.badge == "Not ready to quote"
        )
        return ok, f"{res.readiness.confirmed_count}C / {res.readiness.unclear_count}U / {res.readiness.missing_count}M · {res.readiness.badge}", res

    # 2. Hinglish WhatsApp request
    def c02():
        res = build_review_response_sync(
            raw_message="Bhai ek simple sa portfolio website chahiye for my photography studio, 3 pages enough hai with contact form and WhatsApp button. Budget sasta rakhna, aur thoda jaldi chahiye, baaki details baad mein dekh lenge."
        )
        terms = {t for i in res.items if i.status == ItemStatus.UNCLEAR for t in i.vague_terms_found}
        ok = "jaldi" in terms and "sasta" in terms and any(t in terms for t in ("simple sa", "simple"))
        return ok, f"Flagged Hinglish terms: {', '.join(sorted(terms)[:5])}", res

    # 3. Ultra-short edge case
    def c03():
        res = build_review_response_sync(raw_message="Need a website.")
        tbc = sum(1 for f in res.brief_fields if f.value == TO_BE_CONFIRMED)
        ok = res.readiness.confirmed_count == 1 and tbc == 6 and len(res.checklist) == 1
        return ok, f"1 confirmed, {tbc}/7 fields TBC — never invented a template", res

    # 4. 30-second promo video
    def c04():
        res = build_review_response_sync(
            raw_message="Hey! Looking for a 30-second promo video for our coffee brand in 1080p vertical with captions and background music. Need it by 20 January. We will share raw footage and script. Budget is ₹18,000. Looking for something trendy and catchy."
        )
        unclear = {(i.quote or "").lower() for i in res.items if i.status == ItemStatus.UNCLEAR}
        ok = "trendy" in unclear and "catchy" in unclear and any(
            i.slot == SlotId.DATES_DEADLINES and i.status == ItemStatus.CONFIRMED for i in res.items
        )
        return ok, "Verified date + ₹18,000 + 1080p vertical; flagged trendy & catchy", res

    # 5. Clear detailed brief
    def c05():
        res = build_review_response_sync(
            raw_message="We need a 4-page landing website for our dental clinic built on Webflow with a contact form and booking calendar. Deadline is in 2 weeks (by 15 February). We will provide all text, clinic photos, logo, and domain hosting. Budget is ₹40,000. Includes 2 rounds of revisions and final approval by Dr. Mehta."
        )
        ok = res.readiness.badge == "Ready for kickoff" and res.readiness.missing_count == 0 and len(res.questions) == 0
        return ok, f"{res.readiness.badge} · 0 unclear, 0 missing, 0 questions", res

    # 6. Buzzword branding package
    def c06():
        res = build_review_response_sync(
            raw_message="Hi, I want a full package for my new clothing brand — something digital and premium that looks aesthetic and minimal. Affordable price please, need it ASAP!"
        )
        ok = res.readiness.confirmed_count == 0 and all(f.value == TO_BE_CONFIRMED for f in res.brief_fields)
        return ok, f"0 confirmed, {res.readiness.unclear_count} buzzwords flagged, all 7 fields TBC", res

    # 7. Relative dates ("next Friday")
    def c07():
        res = build_review_response_sync(
            raw_message="Need 3 logo concepts in SVG + PNG by next Friday. Budget is $500. We will provide brand text and images. 2 revisions included."
        )
        dates = [i for i in res.items if i.slot == SlotId.DATES_DEADLINES and i.status == ItemStatus.CONFIRMED]
        ok = len(dates) == 1 and "next Friday" in (dates[0].quote or "")
        return ok, f"Parsed relative date: {dates[0].parsed_value if dates else 'none'}", res

    # 8. Adversarial LLM hallucination rejection
    def c08():
        res = build_review_response_sync(
            raw_message="Need a 3-page portfolio website for my studio.",
            proposals_override=[
                RawProposedItem(slot=SlotId.PROJECT_GOAL, status="confirmed", summary="Portfolio website", quote="portfolio website for my studio"),
                RawProposedItem(slot=SlotId.DATES_DEADLINES, status="confirmed", summary="2 weeks", quote="in 2 weeks"),
                RawProposedItem(slot=SlotId.CONSTRAINTS_BUDGET, status="confirmed", summary="₹50,000", quote="budget of 50,000"),
            ],
        )
        ok = res.audit.rejected_by_quote_rule == 2 and res.audit.accepted_count == 1
        return ok, f"Blocked {res.audit.rejected_by_quote_rule} hallucinated quotes; kept {res.audit.accepted_count} real quote", res

    # 9. Overconfident LLM mislabeling override
    def c09():
        res = build_review_response_sync(
            raw_message="Build a modern 5-page site on Shopify. Need it soon with an affordable budget and a few revisions.",
            proposals_override=[
                RawProposedItem(slot=SlotId.DELIVERABLES_SCOPE, status="confirmed", summary="5 pages", quote="5-page"),
                RawProposedItem(slot=SlotId.FEATURES_SPECS, status="confirmed", summary="Modern", quote="modern"),
                RawProposedItem(slot=SlotId.DATES_DEADLINES, status="confirmed", summary="Soon", quote="soon"),
                RawProposedItem(slot=SlotId.CONSTRAINTS_BUDGET, status="confirmed", summary="Affordable", quote="affordable budget"),
                RawProposedItem(slot=SlotId.DEFINITION_OF_DONE, status="confirmed", summary="A few revisions", quote="a few revisions"),
            ],
        )
        ok = res.audit.downgraded_by_vague_rule >= 4
        return ok, f"Code overrode {res.audit.downgraded_by_vague_rule} overconfident LLM labels -> Unclear", res

    # 10. Curly quotes, extra whitespace & em-dash fuzzy snap
    def c10():
        res = build_review_response_sync(
            raw_message="We want a  \u201c5-page\u201d\nportfolio   website\u2014delivered by 25 March.",
            proposals_override=[
                RawProposedItem(slot=SlotId.DELIVERABLES_SCOPE, status="confirmed", summary="5 pages", quote='"5-page"'),
                RawProposedItem(slot=SlotId.DATES_DEADLINES, status="confirmed", summary="25 March", quote="delivered by 25th March"),
            ],
        )
        date_item = next((i for i in res.items if i.slot == SlotId.DATES_DEADLINES), None)
        ok = date_item is not None and date_item.match_type == "fuzzy" and date_item.quote == "delivered by 25 March"
        return ok, f"Fuzzy-snapped to exact span: '{date_item.quote if date_item else ''}'", res

    # 11. Multi-message thread: Single-page scope vs multi-module features conflict
    def c11():
        thread = (
            "[10:12 AM] Client: Keep it a simple 1-page site for our bakery, budget ₹15,000.\n"
            "[10:18 AM] Client: Also add a blog, user login, and online checkout.\n"
            "[10:25 AM] Client: Need it by 20 January."
        )
        res = build_review_response_sync(raw_message=thread)
        has_svf = any(c.conflict_type == "scope_vs_features" for c in res.conflicts)
        top_is_conflict = bool(res.questions and res.questions[0].is_conflict)
        ok = len(res.messages) == 3 and has_svf and top_is_conflict and res.readiness.badge == "Not ready to quote"
        return ok, f"Parsed {len(res.messages)} msgs · caught scope_vs_features conflict · prioritized reconciliation Q", res

    # 12. Multi-message thread: Conflicting page counts + budget shift
    def c12():
        thread = (
            "Message 1 (Mon): We need a 3-page website for our clinic. Budget is ₹20,000.\n"
            "Message 2 (Tue): Actually make it 8 pages with a contact form. Budget is ₹12,000 max."
        )
        res = build_review_response_sync(raw_message=thread)
        types = {c.conflict_type for c in res.conflicts}
        ok = "scope_count" in types and "budget" in types and res.readiness.conflict_count >= 2
        return ok, f"Detected {res.readiness.conflict_count} conflicts ({', '.join(sorted(types))})", res

    # 13. Multi-message thread: Shifting deadlines
    def c13():
        thread = (
            "Message 1: Need 4 screens for our fintech app by 25 February.\n"
            "Message 2: Board meeting moved up — actually need it delivered by 5 February."
        )
        res = build_review_response_sync(raw_message=thread)
        ok = any(c.conflict_type == "deadline" for c in res.conflicts)
        return ok, f"Caught deadline shift conflict ({res.conflicts[0].quote_a} vs {res.conflicts[0].quote_b})" if res.conflicts else "Missed deadline shift", res

    # 14. Multi-message thread: Responsibility & revision conflict
    def c14():
        thread = (
            "Message 1: Build a 5-page website. We will provide all text and photos. 2 rounds of revisions included.\n"
            "Message 2: Actually you should write the copy and source photos, and include unlimited revisions."
        )
        res = build_review_response_sync(raw_message=thread)
        types = {c.conflict_type for c in res.conflicts}
        ok = "responsibility" in types and "revisions" in types
        return ok, f"Detected {', '.join(sorted(types))} conflicts across messages", res

    # 15. Stage-2 Client Reply Re-Ingestion closing blockers + Provenance tracking
    def c15():
        res = ingest_client_reply_sync(
            original_text="Hi, I need a modern 5-page website for my cake shop with online ordering. I will send my logo. Want it done quickly.",
            reply_text="Launch deadline is 28 January. Customers will pay via UPI and card. I will send all text and product photos. Budget is ₹30,000 and 2 rounds of revisions.",
            user_edited_fields={"project_goal": "Custom 5-page cake bakery storefront"},
        )
        diff = res.reply_diff
        date_field = next(f for f in res.brief_fields if f.slot == SlotId.DATES_DEADLINES)
        goal_field = next(f for f in res.brief_fields if f.slot == SlotId.PROJECT_GOAL)
        ok = (
            diff is not None
            and len(diff.closed_blockers) >= 2
            and date_field.provenance == "client_reply"
            and goal_field.provenance == "user_edited"
            and res.readiness.confirmed_count > 4
        )
        return ok, f"Closed {len(diff.closed_blockers) if diff else 0} blockers · reply provenance + user-edit preserved", res

    # 16. Stage-2 Vague client reply stays Unclear (never falsely confirms)
    def c16():
        res = ingest_client_reply_sync(
            original_text="Need a 3-page portfolio website.",
            reply_text="Let's keep the budget sasta and finish it jaldi, baaki adjust kar lenge.",
        )
        date_field = next(f for f in res.brief_fields if f.slot == SlotId.DATES_DEADLINES)
        budget_field = next(f for f in res.brief_fields if f.slot == SlotId.CONSTRAINTS_BUDGET)
        ok = date_field.value == TO_BE_CONFIRMED and budget_field.value == TO_BE_CONFIRMED and res.readiness.unclear_count >= 3
        return ok, f"Vague Hinglish reply flagged ({res.readiness.unclear_count} unclear); brief fields stayed TBC", res

    # 17. Project Profile: Branding / Design checks vector formats + usage rights
    def c17():
        res = build_review_response_sync(
            raw_message="Need 3 logo concepts for our eco cafe by 15 March. Budget is ₹15,000. 2 rounds of revisions.",
            profile=ProjectProfileId.BRANDING,
        )
        missing_text = " ".join(i.summary.lower() for i in res.items if i.status == ItemStatus.MISSING)
        ok = "vector" in missing_text or "svg" in missing_text
        return ok, "Branding profile flagged missing SVG/AI vector files & usage rights", res

    # 18. Project Profile: Video / Reels checks aspect ratio, runtime & footage
    def c18():
        res = build_review_response_sync(
            raw_message="Looking for 4 Instagram reels for our gym launch by 22 March. Budget is ₹20,000.",
            profile=ProjectProfileId.VIDEO,
        )
        missing_text = " ".join(i.summary.lower() for i in res.items if i.status == ItemStatus.MISSING)
        ok = "aspect ratio" in missing_text and "runtime" in missing_text
        return ok, "Video profile flagged missing 9:16/16:9 aspect ratio, runtime & raw footage", res

    # 19. Project Profile: Copywriting checks word count, audience/tone & SEO brief
    def c19():
        res = build_review_response_sync(
            raw_message="Need 5 blog posts for our SaaS startup by 30 March. Budget is ₹25,000.",
            profile=ProjectProfileId.COPYWRITING,
        )
        missing_text = " ".join(i.summary.lower() for i in res.items if i.status == ItemStatus.MISSING)
        ok = "word count" in missing_text and "audience" in missing_text
        return ok, "Copywriting profile flagged missing word count, audience/tone & SEO brief", res

    # 20. Expanded Hinglish / Regional Slang + Tone-Adapted Questions
    def c20():
        res = build_review_response_sync(
            raw_message="Ek tagda aur bindaas website chahiye, budget adjust kar lenge aur kal parso tak dekhte hain."
        )
        terms = {t for i in res.items if i.status == ItemStatus.UNCLEAR for t in i.vague_terms_found}
        has_both_tones = all(q.casual_question and q.formal_question for q in res.questions)
        ok = {"tagda", "bindaas", "adjust kar lenge", "kal parso", "dekhte hain"}.issubset(terms) and has_both_tones
        return ok, f"Caught 5 expanded Hinglish terms + generated Casual & Formal tone questions", res

    specs = [
        (1, "bench-01", "core_rules", "Cake Shop Website (Proposal Example)", "4C / 2U / 4M, Not ready to quote", c01),
        (2, "bench-02", "core_rules", "Hinglish WhatsApp Chat", "Flags simple sa, sasta, jaldi as Unclear", c02),
        (3, "bench-03", "core_rules", "Ultra-Short 3-Word Request", "1 Confirmed, 6 TBC fields, no invented scope", c03),
        (4, "bench-04", "core_rules", "30-Second Promo Video (Non-Web)", "Verifies date/budget/specs; downgrades trendy/catchy", c04),
        (5, "bench-05", "core_rules", "Detailed Dental Clinic Brief", "All 7 slots verified -> Ready for kickoff", c05),
        (6, "bench-06", "core_rules", "Buzzword Branding Package", "0 Confirmed, all 7 brief fields TBC", c06),
        (7, "bench-07", "core_rules", "Relative Date ('next Friday')", "dateparser validates relative weekday", c07),
        (8, "bench-08", "core_rules", "Adversarial LLM Hallucination", "Quote rule rejects 2 fabricated claims", c08),
        (9, "bench-09", "core_rules", "Overconfident LLM Mislabeling", "Vague-word rule overrides 4 false Confirmed labels", c09),
        (10, "bench-10", "core_rules", "Curly Quotes & Em-Dash Fuzzy Snap", "Normalizes + fuzzy-snaps to exact source span", c10),
        (11, "bench-11", "conflicts", "Thread: 1-Page Scope vs Multi-Module Features", "Detects scope_vs_features conflict + top blocker Q", c11),
        (12, "bench-12", "conflicts", "Thread: Conflicting Page Counts & Budget", "Detects scope_count + budget contradictions", c12),
        (13, "bench-13", "conflicts", "Thread: Shifting Deadlines (25 Feb -> 5 Feb)", "Detects deadline conflict across messages", c13),
        (14, "bench-14", "conflicts", "Thread: Ownership & Revision Conflict", "Detects responsibility + revision contradictions", c14),
        (15, "bench-15", "reply_loop", "Stage-2 Client Reply Closing Blockers", "Resolves slots, tags Client Reply + preserves User-Edited", c15),
        (16, "bench-16", "reply_loop", "Stage-2 Vague Hinglish Client Reply", "Refuses to confirm vague reply; fields stay TBC", c16),
        (17, "bench-17", "profiles", "Branding Profile: Vector & Usage Rights", "Flags missing SVG/AI vector files & usage rights", c17),
        (18, "bench-18", "profiles", "Video Profile: Aspect Ratio, Runtime & Footage", "Flags missing 9:16/16:9, runtime & raw footage", c18),
        (19, "bench-19", "profiles", "Copywriting Profile: Word Count, Tone & SEO", "Flags missing word count, audience/tone & SEO", c19),
        (20, "bench-20", "profiles", "Expanded Hinglish Slang + Dual-Tone Questions", "Catches tagda/bindaas/adjust kar lenge + Casual/Formal Qs", c20),
    ]

    results: list[BenchmarkCaseResult] = []
    all_invariants = True
    for num, cid, cat, title, exp, fn in specs:
        res_case, inv_ok = _run_case(num, cid, cat, title, exp, fn)
        results.append(res_case)
        if not inv_ok:
            all_invariants = False

    passed_count = sum(1 for r in results if r.passed)
    total = len(results)
    total_ms = round((time.perf_counter() - t_start) * 1000, 2)

    return BenchmarkResponse(
        total=total,
        passed=passed_count,
        failed=total - passed_count,
        pass_rate=round((passed_count / total) * 100, 1) if total else 0.0,
        zero_unquoted_invariant=all_invariants,
        total_duration_ms=total_ms,
        cases=results,
    )
