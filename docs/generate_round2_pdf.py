from __future__ import annotations

import argparse
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
    KeepTogether,
)

NAVY = colors.HexColor("#1B365D")
INDIGO = colors.HexColor("#2541B2")
INK = colors.HexColor("#18181B")
MUTED = colors.HexColor("#52525B")
BORDER = colors.HexColor("#D4D4D8")
LIGHT_BG = colors.HexColor("#F4F6FA")
CALLOUT_BG = colors.HexColor("#EEF2FF")
GREEN_BG = colors.HexColor("#ECFDF5")
GREEN_INK = colors.HexColor("#065F46")
AMBER_BG = colors.HexColor("#FFFBEB")
AMBER_INK = colors.HexColor("#92400E")


class NumberedCanvasMixin:
    pass


def build_pdf(output_path: Path, live_url: str, repo_url: str) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title="BriefReady — Round 2 Updated Project Report",
        author="Shruti Mishra (Team StackUp)",
    )

    base = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "BRTitle",
        parent=base["Title"],
        fontName="Helvetica-Bold",
        fontSize=24,
        leading=28,
        textColor=NAVY,
        alignment=TA_CENTER,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "BRSubtitle",
        parent=base["Normal"],
        fontName="Helvetica",
        fontSize=11,
        leading=15,
        textColor=MUTED,
        alignment=TA_CENTER,
        spaceAfter=4,
    )
    round_badge_style = ParagraphStyle(
        "BRRoundBadge",
        parent=base["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10.5,
        leading=14,
        textColor=INDIGO,
        alignment=TA_CENTER,
        spaceAfter=10,
    )
    h1_style = ParagraphStyle(
        "BRH1",
        parent=base["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=17,
        textColor=NAVY,
        spaceBefore=12,
        spaceAfter=5,
        keepWithNext=True,
    )
    h2_style = ParagraphStyle(
        "BRH2",
        parent=base["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=10.5,
        leading=14,
        textColor=INK,
        spaceBefore=7,
        spaceAfter=3,
        keepWithNext=True,
    )
    body_style = ParagraphStyle(
        "BRBody",
        parent=base["Normal"],
        fontName="Helvetica",
        fontSize=9.4,
        leading=13.5,
        textColor=INK,
        spaceAfter=5,
    )
    bullet_style = ParagraphStyle(
        "BRBullet",
        parent=body_style,
        leftIndent=12,
        firstLineIndent=-8,
        spaceAfter=3.5,
    )
    cell_style = ParagraphStyle(
        "BRCell",
        parent=base["Normal"],
        fontName="Helvetica",
        fontSize=8.6,
        leading=11.8,
        textColor=INK,
    )
    cell_bold = ParagraphStyle(
        "BRCellBold",
        parent=cell_style,
        fontName="Helvetica-Bold",
    )
    header_cell = ParagraphStyle(
        "BRHeaderCell",
        parent=cell_bold,
        textColor=NAVY,
    )
    flow_box_style = ParagraphStyle(
        "BRFlowBox",
        parent=cell_style,
        alignment=TA_CENTER,
        fontName="Helvetica-Bold",
        textColor=NAVY,
    )

    usable_w = A4[0] - 36 * mm

    def styled_table(data, col_widths, header_row=True):
        t = Table(data, colWidths=col_widths, repeatRows=1 if header_row else 0)
        cmds = [
            ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 4.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
        ]
        if header_row:
            cmds.extend(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), LIGHT_BG),
                    ("LINEBELOW", (0, 0), (-1, 0), 1.0, NAVY),
                ]
            )
        t.setStyle(TableStyle(cmds))
        return t

    def callout(html_text: str, bg=CALLOUT_BG, border_color=INDIGO):
        tbl = Table([[Paragraph(html_text, body_style)]], colWidths=[usable_w])
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), bg),
                    ("LINEBEFORE", (0, 0), (0, -1), 3, border_color),
                    ("LEFTPADDING", (0, 0), (-1, -1), 10),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                    ("TOPPADDING", (0, 0), (-1, -1), 7),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        return tbl

    story = []

    # --- COVER HEADER ---
    story.append(Paragraph("BriefReady", title_style))
    story.append(
        Paragraph(
            "Turning a vague client message into a verified project brief without guessing",
            subtitle_style,
        )
    )
    story.append(Paragraph("Round 2 Submission — Updated Project Report", round_badge_style))
    story.append(Spacer(1, 2))

    # --- METADATA & SUBMISSION LINKS TABLE ---
    meta_rows = [
        [Paragraph("<b>Team Name</b>", cell_bold), Paragraph("StackUp", cell_style)],
        [Paragraph("<b>Team Size &amp; Leader</b>", cell_bold), Paragraph("1 (Solo Participant) — Shruti Mishra (shruti.celledge@gmail.com)", cell_style)],
        [Paragraph("<b>Institution &amp; Year</b>", cell_bold), Paragraph("Thakur Shyamnarayan Engineering College (TSEC), Mumbai · SE Computer Engineering", cell_style)],
        [Paragraph("<b>Working Project Link</b>", cell_bold), Paragraph(f'<link href="{xml_escape(live_url)}" color="#2541B2"><u>{xml_escape(live_url)}</u></link>', cell_style)],
        [Paragraph("<b>Source-Code Repository</b>", cell_bold), Paragraph(f'<link href="{xml_escape(repo_url)}" color="#2541B2"><u>{xml_escape(repo_url)}</u></link>', cell_style)],
        [Paragraph("<b>Automated Verification</b>", cell_bold), Paragraph("19 / 19 pytest tests passing (10 messy-request benchmark tests + 9 API &amp; security tests) · 0 unquoted Confirmed items", cell_style)],
    ]
    story.append(styled_table(meta_rows, [usable_w * 0.30, usable_w * 0.70], header_row=False))
    story.append(Spacer(1, 7))

    story.append(
        callout(
            "<b>Round 2 Milestone Summary:</b> All eight Core Round 2 features planned in the Round 1 proposal "
            "are implemented, tested, and working end-to-end. A freelancer pastes any informal English or Hinglish "
            "client message and receives a split-screen audit against seven fixed decision slots, verified by four "
            "deterministic Python rules (Quote, Vague-word, Value, Blank), a code-computed readiness badge, an "
            "editable brief and checklist built strictly from confirmed items, and up to six prioritised client questions."
        )
    )
    story.append(Spacer(1, 4))

    # --- SECTION 1: COMPLETED FEATURES ---
    story.append(Paragraph("1. List of Completed Features (Round 2)", h1_style))
    story.append(
        Paragraph(
            "Every feature marked <b>Core (Round 2)</b> in Section 5 of the Round 1 proposal is complete, "
            "along with the 10-messy-request pytest benchmark suite brought forward to validate correctness early.",
            body_style,
        )
    )

    feature_rows = [
        [
            Paragraph("Feature", header_cell),
            Paragraph("Status", header_cell),
            Paragraph("What Was Built &amp; Verified", header_cell),
        ],
        [
            Paragraph("<b>Paste Input + Preserved Original View</b>", cell_bold),
            Paragraph("<font color='#065F46'><b>Completed</b></font>", cell_style),
            Paragraph("Multi-line message input with Ctrl+Enter submit, 6 one-click sample requests (cake shop example, Hinglish WhatsApp, ultra-short edge case, 30s promo video, high-readiness brief, buzzword branding), and lossless rendering of the unchanged original text.", cell_style),
        ],
        [
            Paragraph("<b>Seven Fixed Decision Slots Audit</b>", cell_bold),
            Paragraph("<font color='#065F46'><b>Completed</b></font>", cell_style),
            Paragraph("Every message is audited against all 7 fixed slots (Project goal, Deliverables/scope, Features/specs, Dates/deadlines, Responsibilities, Constraints/budget, Definition of done) with Confirmed, Unclear, and Missing labels plus status filter pills.", cell_style),
        ],
        [
            Paragraph("<b>Four Deterministic Code Rules</b>", cell_bold),
            Paragraph("<font color='#065F46'><b>Completed</b></font>", cell_style),
            Paragraph("(1) Quote rule: normalizes spacing/curly quotes/case, computes exact character offsets in code, supports >=86% token-window fuzzy snap, and rejects hallucinated quotes. (2) Vague-word rule: English + Hinglish list (e.g. modern, quickly, ASAP, jaldi, sasta, dekh lenge) forces Unclear per claim. (3) Value rule: dateparser + count/budget/revision checks. (4) Blank rule: brief &amp; checklist built purely by code from Confirmed items only.", cell_style),
        ],
        [
            Paragraph("<b>Inspectable 4-Rule Code Audit Drawer</b>", cell_bold),
            Paragraph("<font color='#065F46'><b>Completed</b></font>", cell_style),
            Paragraph("Expandable audit panel showing total proposed claims, quote-verified count, vague-rule downgrades, value-rule downgrades, and rejected unverified quotes — plus per-item rule traces.", cell_style),
        ],
        [
            Paragraph("<b>Code-Computed Readiness &amp; Blockers</b>", cell_bold),
            Paragraph("<font color='#065F46'><b>Completed</b></font>", cell_style),
            Paragraph("Deterministic counts (Confirmed / Unclear / Missing), badge (Not ready to quote / Needs clarification / Ready for kickoff), and explicit quote blockers (e.g. deadline, content ownership, payment flow) with no AI-invented percentage.", cell_style),
        ],
        [
            Paragraph("<b>Bidirectional Split-Screen Highlighting</b>", cell_bold),
            Paragraph("<font color='#065F46'><b>Completed</b></font>", cell_style),
            Paragraph("Sticky left pane highlights Confirmed (green) and Unclear (amber wavy underline) spans via lossless interval segmentation. Clicking any slot item scrolls and rings its quote; clicking a highlight jumps to its slot.", cell_style),
        ],
        [
            Paragraph("<b>Editable Project Brief &amp; Checklist</b>", cell_bold),
            Paragraph("<font color='#065F46'><b>Completed</b></font>", cell_style),
            Paragraph("7-field editable brief showing “To be confirmed” for every unverified gap, interactive deliverables checklist (check, edit inline, add, remove), and accessible Copy Brief button with live status confirmation.", cell_style),
        ],
        [
            Paragraph("<b>Prioritised Client Questions (&lt;= 6)</b>", cell_bold),
            Paragraph("<font color='#065F46'><b>Completed</b></font>", cell_style),
            Paragraph("Merged and prioritised questions grouped into Blockers (ask before quoting) and Kickoff clarifications, capped at 6, individually editable/toggleable, with a one-click Copy Questions button formatted for WhatsApp/email.", cell_style),
        ],
        [
            Paragraph("<b>Honest Limited Offline Mode</b>", cell_bold),
            Paragraph("<font color='#065F46'><b>Completed</b></font>", cell_style),
            Paragraph("Works with zero API keys or when an LLM provider is unreachable. Uses deterministic pattern extraction through the exact same 4 code rules, displays an honest on-screen banner, and includes a Force Offline Mode toggle.", cell_style),
        ],
        [
            Paragraph("<b>10-Messy-Request Pytest Benchmark</b>", cell_bold),
            Paragraph("<font color='#065F46'><b>Completed</b></font>", cell_style),
            Paragraph("Automated pytest suite covering 10 messy scenarios (worked example, Hinglish chat, 3-word edge case, video brief, clear brief, buzzwords, relative dates, LLM hallucination rejection, LLM mislabeling override, curly-quote/em-dash fuzzy snap) plus 9 FastAPI API &amp; security tests — 19/19 passing.", cell_style),
        ],
    ]
    story.append(styled_table(feature_rows, [usable_w * 0.27, usable_w * 0.13, usable_w * 0.60]))
    story.append(Spacer(1, 6))

    # --- SECTION 2: TECHNOLOGY & IMPLEMENTATION DETAILS ---
    story.append(Paragraph("2. Technology Stack and Implementation Details", h1_style))

    tech_rows = [
        [
            Paragraph("Layer", header_cell),
            Paragraph("Technology Used", header_cell),
            Paragraph("Implementation Role &amp; Key Files", header_cell),
        ],
        [
            Paragraph("<b>Frontend</b>", cell_bold),
            Paragraph("React 19, Vite 6, Plain CSS (no UI bloat)", cell_style),
            Paragraph("Modular split-screen UI in <i>frontend/src/</i> (App.jsx, OriginalMessagePane, ReviewPane, EditableBriefPane, QuestionsPane, CopyButton) using responsive CSS Grid, logical properties, WCAG-accessible labels, and live clipboard announcements.", cell_style),
        ],
        [
            Paragraph("<b>Backend API</b>", cell_bold),
            Paragraph("Python + FastAPI + Uvicorn + Pydantic v2", cell_style),
            Paragraph("Stateless REST API in <i>backend/app/main.py</i> exposing <b>GET /api/health</b>, <b>GET /api/samples</b>, and <b>POST /api/review</b>. Strict Pydantic v2 models reject malformed slots or statuses before validation.", cell_style),
        ],
        [
            Paragraph("<b>Validation Engine</b>", cell_bold),
            Paragraph("Python stdlib (re, difflib), dateparser", cell_style),
            Paragraph("Four isolated modules: <i>quote_matcher.py</i> (index-mapped normalization + token-window fuzzy snap), <i>vague_words.py</i> (90+ English &amp; Hinglish terms), <i>value_checker.py</i> (dateparser + count/money/revision rules), and <i>validator.py</i>.", cell_style),
        ],
        [
            Paragraph("<b>AI &amp; Offline Extractors</b>", cell_bold),
            Paragraph("httpx async client (Gemini / OpenAI / Groq / OpenRouter) + deterministic extractor", cell_style),
            Paragraph("<i>llm_extractor.py</i> keeps API keys strictly on the backend and enforces JSON-only atomic quotes. <i>offline_extractor.py</i> guarantees zero-key operation and graceful fallback.", cell_style),
        ],
        [
            Paragraph("<b>Brief &amp; Question Builder</b>", cell_bold),
            Paragraph("Pure deterministic Python", cell_style),
            Paragraph("<i>brief_builder.py</i> computes missing slots, domain sub-gaps, readiness badge, editable brief fields (“To be confirmed” blanks), checklist items, and merged &lt;=6 questions — the AI never writes these.", cell_style),
        ],
        [
            Paragraph("<b>Security Hardening</b>", cell_bold),
            Paragraph("Stdlib rate limiter + FastAPI/Vercel headers", cell_style),
            Paragraph("<i>security.py</i> enforces per-IP sliding-window rate limiting (30 req/min on <b>POST /api/review</b>), 64 KB payload caps, strict CORS, CSP &amp; HTTP security headers (<i>vercel.json</i> + <i>main.py</i>), and header-based Gemini API auth (<i>x-goog-api-key</i>).", cell_style),
        ],
        [
            Paragraph("<b>Testing &amp; Deployment</b>", cell_bold),
            Paragraph("pytest + TestClient; Vercel + Render", cell_style),
            Paragraph("<i>backend/tests/test_10_messy_requests.py</i> &amp; <i>test_api.py</i> (19/19 passing). Deployment blueprints ready via <i>render.yaml</i> (backend) and <i>frontend/vercel.json</i> (frontend).", cell_style),
        ],
    ]
    story.append(styled_table(tech_rows, [usable_w * 0.19, usable_w * 0.28, usable_w * 0.53]))
    story.append(Spacer(1, 7))

    # Architecture Flow Diagram (matching Round 1 style)
    story.append(Paragraph("2.1 End-to-End Request Verification Pipeline", h2_style))
    flow_steps = [
        "1. Browser (React + Vite): User pastes raw client message (or selects sample) -> POST /api/review",
        "2. FastAPI Backend (stateless): Selects AI Extractor (if backend key configured) or Limited Offline Extractor",
        "3. Strict Pydantic v2 Schema Filter: Drops any item with invalid slot ID or status",
        "4. Four Deterministic Code Rules: Quote Rule (exact/fuzzy offsets) -> Vague-Word Rule -> Value Rule -> Blank Rule",
        "5. Deterministic Builder (Code Only): Computes Missing gaps, Readiness badge, Editable Brief, Checklist, & <=6 Questions",
        "6. Split-Screen Workspace: Renders lossless highlighted original text beside interactive 7-slot audit & Copy tools",
    ]
    flow_rows = []
    for idx, step in enumerate(flow_steps):
        flow_rows.append([Paragraph(step, flow_box_style)])
        if idx < len(flow_steps) - 1:
            flow_rows.append([Paragraph("▼", ParagraphStyle("Arrow", parent=cell_style, alignment=TA_CENTER, textColor=INDIGO, fontSize=8))])
    flow_tbl = Table(flow_rows, colWidths=[usable_w])
    flow_style_cmds = [
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
    ]
    for r in range(0, len(flow_rows), 2):
        flow_style_cmds.extend(
            [
                ("BACKGROUND", (0, r), (0, r), LIGHT_BG),
                ("BOX", (0, r), (0, r), 0.7, INDIGO),
                ("TOPPADDING", (0, r), (0, r), 4.5),
                ("BOTTOMPADDING", (0, r), (0, r), 4.5),
            ]
        )
    flow_tbl.setStyle(TableStyle(flow_style_cmds))
    story.append(flow_tbl)
    story.append(Spacer(1, 5))

    story.append(Paragraph("2.2 How the Hardest Technical Problem Was Solved", h2_style))
    story.append(
        Paragraph(
            "Keeping every claim strictly anchored to the client’s real words without false rejections required "
            "building a <b>character-index-mapped normalizer</b> in <i>quote_matcher.py</i>. Both the original text "
            "and proposed quote are normalized (straightening curly quotes and dashes, collapsing whitespace, lowercasing) "
            "while preserving a 1:1 map back to exact original character indices. If an exact normalized substring match "
            "fails (for instance, an LLM writing “25th March” when the message says “25 March”), a sliding token-window "
            "fuzzy matcher (threshold >= 0.86, splitting cleanly across punctuation and em-dashes) snaps back to the exact "
            "source substring and offsets. Anything below 0.86 is rejected and logged in the audit drawer. On the frontend, "
            "<i>OriginalMessagePane</i> builds non-overlapping boundary intervals so even adjacent or nested quotes highlight "
            "cleanly without ever altering a single character of the original message.",
            body_style,
        )
    )

    # --- SECTION 3: EXPLANATION OF CHANGES TO ORIGINAL PLAN ---
    story.append(Paragraph("3. Explanation of Changes Made to the Original Plan", h1_style))
    story.append(
        Paragraph(
            "BriefReady stayed faithful to its Round 1 problem statement, seven-slot framework, and zero-hallucination "
            "architecture. Five targeted engineering adjustments were made during Round 2 implementation to strengthen "
            "reliability, transparency, and testability:",
            body_style,
        )
    )

    change_rows = [
        [
            Paragraph("Area", header_cell),
            Paragraph("Original Round 1 Plan", header_cell),
            Paragraph("Round 2 Adjustment &amp; Why", header_cell),
        ],
        [
            Paragraph("<b>1. Multi-Provider LLM Adapter + Offline Toggle</b>", cell_bold),
            Paragraph("Single hosted LLM called from backend; fallback only on outage.", cell_style),
            Paragraph("Implemented a server-side provider adapter supporting Gemini, OpenAI, Groq, and OpenRouter via environment variables plus an explicit “Force offline mode” toggle in the UI. This prevents single-provider free-tier rate limits during live demos and lets evaluators directly compare offline code rules.", cell_style),
        ],
        [
            Paragraph("<b>2. Sub-Gap Blocker Detection Inside Partial Slots</b>", cell_bold),
            Paragraph("Mark a slot Missing only when completely empty.", cell_style),
            Paragraph("Testing the cake-shop example revealed that a partially filled slot (e.g. “I will send my logo” or “online ordering”) still hides critical blockers (who supplies text/photos; which payment methods apply). Adding deterministic sub-gap rules caught these while avoiding false alarms on non-payment bookings.", cell_style),
        ],
        [
            Paragraph("<b>3. Inspectable 4-Rule Audit Drawer</b>", cell_bold),
            Paragraph("Run code validation silently before returning JSON.", cell_style),
            Paragraph("Added a collapsible 4-Rule Audit panel and per-item rule traces so freelancers and judges can inspect exact quote offsets, vague-rule downgrades, value-rule checks, and rejected LLM hallucinations directly in the UI.", cell_style),
        ],
        [
            Paragraph("<b>4. Pytest 10-Request Suite Built in Round 2</b>", cell_bold),
            Paragraph("Planned to execute and fix test failures in Round 3.", cell_style),
            Paragraph("Built and ran the full 10-messy-request suite + 9 API &amp; security tests in Round 2. It immediately caught two subtle defects (em-dash boundary tokenization in fuzzy quote matching and over-broad booking payment detection) and verified rate limiting, CORS, and header auth — leaving Round 2 at 19/19 passing.", cell_style),
        ],
        [
            Paragraph("<b>5. Scope Control on Round 3 Stretch Items</b>", cell_bold),
            Paragraph("Defer tone toggle, conflict detection, user-edit tags, and export to Round 3.", cell_style),
            Paragraph("Strictly honored Round 1 scope control: kept Round 2 focused on a rock-solid core workbench and promoted these stretch ideas into three cohesive, high-impact Round 3 product additions.", cell_style),
        ],
    ]
    story.append(styled_table(change_rows, [usable_w * 0.24, usable_w * 0.26, usable_w * 0.50]))
    story.append(Spacer(1, 7))

    # --- SECTION 4: THREE MAJOR MEANINGFUL IMPROVEMENTS FOR ROUND 3 ---
    story.append(Paragraph("4. Three Major Improvements Planned for Round 3", h1_style))
    story.append(
        Paragraph(
            "Each Round 3 addition solves a real workflow failure freelancers hit after auditing a single message. "
            "All three are substantive product and algorithmic capabilities — not cosmetic or visual tweaks.",
            body_style,
        )
    )

    imp_blocks = [
        (
            "Improvement 1: Multi-Message Thread Ingestion & Contradiction / Conflict Detection Engine",
            "<b>Why it matters:</b> Real client requests rarely arrive in one tidy paragraph. Freelancers receive "
            "scattered WhatsApp bursts or email chains where clients contradict earlier messages (e.g., Message 1: "
            "<i>“Keep it a simple 1-page site, budget Rs. 15,000”</i> -> Message 3: <i>“Also add a blog, user login, and "
            "online checkout”</i>). Missing these contradictions leads directly to scope creep and unpaid rework.<br/>"
            "<b>What will be built:</b> (1) A multi-message thread mode that preserves message boundaries and speaker/timestamp "
            "labels in the left pane; (2) a dedicated <b>Conflict Detector</b> combining deterministic cross-slot checks "
            "(conflicting page/deliverable counts, shifting deadlines, mutually exclusive budgets, or single-page scope "
            "paired with multi-module features) with LLM candidate flagging verified by the Quote rule; (3) an explicit "
            "<b>Conflict status</b> citing <i>both</i> verbatim quotes side-by-side, highlighting both spans simultaneously "
            "when clicked, and injecting a high-priority reconciliation question at the top of the blocker list.",
        ),
        (
            "Improvement 2: Client Reply Re-Ingestion, Provenance Tracking &amp; Brief Diff Closure Loop",
            "<b>Why it matters:</b> Round 2 ends once the freelancer copies the questions. When the client replies with "
            "answers, the freelancer still has to manually update every brief field, track which gaps closed vs. remained "
            "vague, and distinguish client-stated facts from freelancer assumptions.<br/>"
            "<b>What will be built:</b> (1) A <b>“Paste Client Reply”</b> Stage-2 workflow that ingests the client’s response "
            "against the active brief and re-runs all four code rules to automatically resolve previously Missing or Unclear "
            "slots with fresh verbatim reply quotes; (2) per-field <b>Provenance Badges</b> (<i>Verified: Initial Message</i>, "
            "<i>Verified: Client Reply</i>, and <i>User-Edited</i> whenever the freelancer manually fills or overrides a field) "
            "so nobody confuses a freelancer note with a client quote; and (3) a visual <b>Before -> After Brief Diff</b> "
            "highlighting closed blockers, newly added scope items, and the updated readiness state.",
        ),
        (
            "Improvement 3: Project-Type Audit Profiles, Tone-Adapted Follow-Ups, Sign-Off Export &amp; Live Benchmark Harness",
            "<b>Why it matters:</b> Different freelance disciplines have different hidden quote blockers (video editors "
            "need aspect ratio, runtime, and raw-footage ownership; logo designers need vector deliverables and usage rights; "
            "web developers need hosting and payment gateways). Freelancers also need client-ready output formats and measurable "
            "proof that the rules hold across messy real-world inputs.<br/>"
            "<b>What will be built:</b> (1) Selectable <b>Project-Type Profiles</b> (Web/App, Branding/Design, Video/Reels, "
            "Copywriting) that plug domain-specific sub-gap blockers and tailored follow-up templates into the 7 core slots "
            "plus an expanded Hinglish/regional vague-word dictionary; (2) a <b>Casual (WhatsApp) vs. Formal (Email) tone "
            "toggle</b> for copied questions alongside structured <b>Markdown &amp; Client Sign-Off PDF export</b> preserving "
            "quote evidence and “To be confirmed” markers; and (3) an in-app <b>Benchmark Pass-Score View</b> running an "
            "expanded 20-request messy evaluation suite so rule accuracy is transparently measurable inside the product.",
        ),
    ]

    for heading, desc in imp_blocks:
        card = Table(
            [
                [Paragraph(f"<b>{heading}</b>", ParagraphStyle("ImpTitle", parent=h2_style, textColor=NAVY, spaceBefore=0, spaceAfter=2))],
                [Paragraph(desc, body_style)],
            ],
            colWidths=[usable_w],
        )
        card.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), LIGHT_BG),
                    ("BACKGROUND", (0, 1), (-1, 1), colors.white),
                    ("BOX", (0, 0), (-1, -1), 0.7, BORDER),
                    ("LINEBEFORE", (0, 0), (0, -1), 3, INDIGO),
                    ("LEFTPADDING", (0, 0), (-1, -1), 9),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(KeepTogether([card, Spacer(1, 6)]))

    # --- SECTION 5: AUTOMATED BENCHMARK PROOF ---
    story.append(Spacer(1, 2))
    story.append(Paragraph("5. Automated Benchmark Proof (10 Messy Requests + 9 API &amp; Security Tests)", h1_style))
    story.append(
        Paragraph(
            "Every test in <i>backend/tests/</i> asserts the core Round 1 invariant: <b>zero Confirmed or Unclear "
            "items without an exact verbatim character span in the original text</b>. Current score: <b>19 / 19 passing</b>.",
            body_style,
        )
    )
    bench_rows = [
        [
            Paragraph("#", header_cell),
            Paragraph("Test Scenario", header_cell),
            Paragraph("What Code Verified", header_cell),
            Paragraph("Result", header_cell),
        ],
        [Paragraph("1", cell_style), Paragraph("Cake Shop Website (Proposal Example)", cell_bold), Paragraph("4 Confirmed, 2 Unclear (“modern”, “quickly”), 4 Missing, Not ready to quote, <=6 questions", cell_style), Paragraph("<font color='#065F46'><b>PASS</b></font>", cell_style)],
        [Paragraph("2", cell_style), Paragraph("Hinglish WhatsApp Chat", cell_bold), Paragraph("Flags “simple sa”, “sasta”, “jaldi”, “baad mein”, “dekh lenge” as Unclear while keeping “3 pages” Confirmed", cell_style), Paragraph("<font color='#065F46'><b>PASS</b></font>", cell_style)],
        [Paragraph("3", cell_style), Paragraph("Ultra-Short Edge Case (“Need a website.”)", cell_bold), Paragraph("1 Confirmed (“website”), 6 “To be confirmed” brief fields, 1-item checklist — never invents a 5-page template", cell_style), Paragraph("<font color='#065F46'><b>PASS</b></font>", cell_style)],
        [Paragraph("4", cell_style), Paragraph("30-Second Promo Video (Non-Web)", cell_bold), Paragraph("Verifies date (“by 20 January”), budget (“Rs. 18,000”), 1080p vertical; downgrades “trendy”, “catchy”", cell_style), Paragraph("<font color='#065F46'><b>PASS</b></font>", cell_style)],
        [Paragraph("5", cell_style), Paragraph("Clear Detailed Brief (Dental Clinic)", cell_bold), Paragraph("All 7 slots verified -> 0 Unclear, 0 Missing, badge = Ready for kickoff, 0 follow-up questions", cell_style), Paragraph("<font color='#065F46'><b>PASS</b></font>", cell_style)],
        [Paragraph("6", cell_style), Paragraph("Buzzword Branding Package", cell_bold), Paragraph("“full package”, “something digital”, “premium”, “affordable”, “ASAP” -> 0 Confirmed, all brief fields TBC", cell_style), Paragraph("<font color='#065F46'><b>PASS</b></font>", cell_style)],
        [Paragraph("7", cell_style), Paragraph("Relative Dates (“next Friday”)", cell_bold), Paragraph("dateparser &amp; value rule validate relative weekday deadline alongside counts, formats, and USD budget", cell_style), Paragraph("<font color='#065F46'><b>PASS</b></font>", cell_style)],
        [Paragraph("8", cell_style), Paragraph("Adversarial LLM Hallucination", cell_bold), Paragraph("Fabricated deadline &amp; budget quotes rejected by Quote rule (rejected_by_quote_rule = 2); brief stays TBC", cell_style), Paragraph("<font color='#065F46'><b>PASS</b></font>", cell_style)],
        [Paragraph("9", cell_style), Paragraph("Overconfident LLM Mislabeling", cell_bold), Paragraph("Code overrides LLM when “modern”, “soon”, “affordable”, “a few revisions” are falsely proposed as Confirmed", cell_style), Paragraph("<font color='#065F46'><b>PASS</b></font>", cell_style)],
        [Paragraph("10", cell_style), Paragraph("Curly Quotes, Spaces &amp; Em-Dash Drift", cell_bold), Paragraph("Normalizes curly quotes &amp; whitespace; fuzzy-snaps “delivered by 25th March” -> exact span “delivered by 25 March”", cell_style), Paragraph("<font color='#065F46'><b>PASS</b></font>", cell_style)],
        [Paragraph("11–14", cell_style), Paragraph("FastAPI Integration Suite", cell_bold), Paragraph("Verifies /api/health, /api/samples, /api/review offline payload accuracy, and 400 rejection on blank input", cell_style), Paragraph("<font color='#065F46'><b>PASS</b></font>", cell_style)],
        [Paragraph("15–19", cell_style), Paragraph("API Security Hardening Suite", cell_bold), Paragraph("Verifies security headers &amp; Cache-Control, strict CORS blocking untrusted origins, 429 rate limiting, 413 payload cap, and Gemini x-goog-api-key header auth", cell_style), Paragraph("<font color='#065F46'><b>PASS</b></font>", cell_style)],
    ]
    story.append(styled_table(bench_rows, [usable_w * 0.08, usable_w * 0.28, usable_w * 0.54, usable_w * 0.10]))

    # --- FOOTER CALLBACK ---
    def draw_footer(canvas, doc_obj):
        canvas.saveState()
        canvas.setStrokeColor(BORDER)
        canvas.setLineWidth(0.5)
        canvas.line(18 * mm, 13 * mm, A4[0] - 18 * mm, 13 * mm)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(MUTED)
        canvas.drawCentredString(
            A4[0] / 2,
            8.5 * mm,
            f"BriefReady  |  Round 2 Submission  |  Shruti Mishra (Team StackUp)  |  Page {doc_obj.page}",
        )
        canvas.restoreState()

    doc.build(story, onFirstPage=draw_footer, onLaterPages=draw_footer)
    print(f"Generated PDF: {output_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate BriefReady Round 2 Submission PDF.")
    parser.add_argument(
        "--live-url",
        default="https://brief-ready-gules.vercel.app",
        help="Live working project URL",
    )
    parser.add_argument(
        "--repo-url",
        default="https://github.com/shrutimishra1029/BriefReady",
        help="GitHub source-code repository URL",
    )
    parser.add_argument(
        "--out",
        default=str(Path(__file__).resolve().parent / "BriefReady_Round2_Submission.pdf"),
        help="Output PDF file path",
    )
    args = parser.parse_args()
    build_pdf(Path(args.out), args.live_url, args.repo_url)


if __name__ == "__main__":
    main()
