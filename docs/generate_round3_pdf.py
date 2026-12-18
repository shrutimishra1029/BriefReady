from __future__ import annotations

import argparse
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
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
PURPLE_BG = colors.HexColor("#F5F3FF")
PURPLE_INK = colors.HexColor("#5B21B6")


def build_pdf(output_path: Path, live_url: str, repo_url: str) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=17 * mm,
        rightMargin=17 * mm,
        topMargin=17 * mm,
        bottomMargin=17 * mm,
        title="BriefReady — Round 3 Final Build Project Report",
        author="Shruti Mishra (Team StackUp)",
    )

    base = getSampleStyleSheet()
    usable_w = A4[0] - 34 * mm

    title_style = ParagraphStyle(
        "R3Title",
        parent=base["Title"],
        fontName="Helvetica-Bold",
        fontSize=23,
        leading=27,
        textColor=NAVY,
        alignment=TA_CENTER,
        spaceAfter=3,
    )
    subtitle_style = ParagraphStyle(
        "R3Sub",
        parent=base["Normal"],
        fontName="Helvetica",
        fontSize=10.5,
        leading=14,
        textColor=MUTED,
        alignment=TA_CENTER,
        spaceAfter=4,
    )
    badge_style = ParagraphStyle(
        "R3Badge",
        parent=base["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10.2,
        leading=13.5,
        textColor=INDIGO,
        alignment=TA_CENTER,
        spaceAfter=9,
    )
    h1_style = ParagraphStyle(
        "R3H1",
        parent=base["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=12.5,
        leading=16,
        textColor=NAVY,
        spaceBefore=11,
        spaceAfter=4.5,
        keepWithNext=True,
    )
    h2_style = ParagraphStyle(
        "R3H2",
        parent=base["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=10,
        leading=13.5,
        textColor=INK,
        spaceBefore=6,
        spaceAfter=2.5,
        keepWithNext=True,
    )
    body_style = ParagraphStyle(
        "R3Body",
        parent=base["Normal"],
        fontName="Helvetica",
        fontSize=9.1,
        leading=13.2,
        textColor=INK,
        spaceAfter=4.5,
    )
    cell_style = ParagraphStyle(
        "R3Cell",
        parent=base["Normal"],
        fontName="Helvetica",
        fontSize=8.4,
        leading=11.6,
        textColor=INK,
    )
    cell_bold = ParagraphStyle(
        "R3CellBold",
        parent=cell_style,
        fontName="Helvetica-Bold",
    )
    header_cell = ParagraphStyle(
        "R3HeaderCell",
        parent=cell_bold,
        textColor=NAVY,
    )

    def styled_table(data, col_widths, header_row=True):
        t = Table(data, colWidths=col_widths, repeatRows=1 if header_row else 0)
        cmds = [
            ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 4.2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4.2),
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
                    ("LEFTPADDING", (0, 0), (-1, -1), 9),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                    ("TOPPADDING", (0, 0), (-1, -1), 6.5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        return tbl

    story = []

    # Cover Header
    story.append(Paragraph("BriefReady", title_style))
    story.append(
        Paragraph(
            "Turning vague client messages &amp; chat threads into verified, sign-off-ready project briefs without guessing",
            subtitle_style,
        )
    )
    story.append(Paragraph("Round 3 Final Submission — TryHackingMe Hackathon (Top 50 Finalist)", badge_style))

    # Metadata & Links Table
    meta_rows = [
        [Paragraph("<b>Team Name &amp; Leader</b>", cell_bold), Paragraph("Team StackUp — Shruti Mishra (Solo Participant · shruti.celledge@gmail.com)", cell_style)],
        [Paragraph("<b>Institution</b>", cell_bold), Paragraph("Thakur Shyamnarayan Engineering College (TSEC), Mumbai · SE Computer Engineering", cell_style)],
        [Paragraph("<b>Final Working Project Link</b>", cell_bold), Paragraph(f'<link href="{xml_escape(live_url)}" color="#2541B2"><u>{xml_escape(live_url)}</u></link>', cell_style)],
        [Paragraph("<b>Source-Code Repository</b>", cell_bold), Paragraph(f'<link href="{xml_escape(repo_url)}" color="#2541B2"><u>{xml_escape(repo_url)}</u></link>', cell_style)],
        [Paragraph("<b>Automated Test &amp; Benchmark Proof</b>", cell_bold), Paragraph("26 / 26 pytest tests passing + Live In-App 20 / 20 Benchmark Harness (100%) · 0 unquoted Confirmed items", cell_style)],
    ]
    story.append(styled_table(meta_rows, [usable_w * 0.30, usable_w * 0.70], header_row=False))
    story.append(Spacer(1, 6))

    story.append(
        callout(
            "<b>Final Round Delivery Summary:</b> Every one of the three major improvements promised in Round 2 is "
            "fully implemented, tested, and working end-to-end in the live application: (1) Multi-Message Thread "
            "Ingestion &amp; Contradiction/Conflict Detection Engine, (2) Stage-2 Client Reply Re-Ingestion with "
            "Per-Field Provenance Tracking &amp; Visual Before -&gt; After Brief Diff, and (3) Selectable Project-Type "
            "Audit Profiles, Casual/Formal Tone Toggle, Client Sign-Off PDF &amp; Markdown Exports, and a Live "
            "In-App 20-Request Benchmark Harness — plus local session persistence and full mobile responsiveness."
        )
    )
    story.append(Spacer(1, 4))

    # SECTION 1: COMPLETE LIST OF FEATURES & ALL 3 PROMISED ROUND 3 IMPROVEMENTS
    story.append(Paragraph("1. Completed Round 3 Improvements &amp; Full Feature List", h1_style))
    story.append(
        Paragraph(
            "<b>Core Platform (Rounds 1–2, completed &amp; hardened):</b> Paste input with 6+ sample requests &amp; lossless original text view; "
            "7 fixed decision-slot audit (Confirmed / Unclear / Missing); 4 deterministic Python verification rules (Quote, Vague-word, Value, Blank); "
            "inspectable 4-Rule Code Verification drawer with Force Offline toggle; code-computed readiness badge &amp; blockers; clickable bidirectional "
            "split-screen highlighting; editable 7-field draft brief (gaps marked “To be confirmed”); interactive deliverables checklist; prioritised "
            "client questions (&lt;=6) with one-click Copy buttons; responsive desktop/tablet/mobile UI; and production API security hardening "
            "(per-IP rate limiting, strict CORS, CSP, payload caps).",
            body_style,
        )
    )

    imp_rows = [
        [
            Paragraph("Promised Improvement", header_cell),
            Paragraph("Status", header_cell),
            Paragraph("What Was Built &amp; How It Changes User Workflow", header_cell),
        ],
        [
            Paragraph("<b>Improvement 1: Multi-Message Thread Ingestion &amp; Conflict Detection Engine</b>", cell_bold),
            Paragraph("<font color='#065F46'><b>Shipped</b></font>", cell_style),
            Paragraph(
                "Built <i>thread_parser.py</i> + <i>conflict_detector.py</i> + UI <b>Thread Builder</b> &amp; WhatsApp auto-thread parser. "
                "Preserves message boundaries, senders, and timestamps in the sticky left pane while detecting 6 contradiction types "
                "(single-page scope vs. multi-module features, conflicting deliverable counts, shifting deadlines, mutually exclusive budgets, "
                "content ownership clashes, and revision-limit clashes). Every conflict cites <i>both</i> verbatim quotes side-by-side, "
                "highlights both spans simultaneously when clicked, blocks quoting readiness, and injects a top-priority reconciliation question.",
                cell_style,
            ),
        ],
        [
            Paragraph("<b>Improvement 2: Client Reply Re-Ingestion, Provenance Tracking &amp; Brief Diff Loop</b>", cell_bold),
            Paragraph("<font color='#065F46'><b>Shipped</b></font>", cell_style),
            Paragraph(
                "Built <i>reply_engine.py</i> + <b>POST /api/review/reply</b> + Stage-2 <b>Paste Client Reply</b> panel (with 1-click sample replies). "
                "Re-runs all 4 deterministic code rules + Conflict Detector on the client’s follow-up message, appends it to the left timeline, "
                "automatically closes resolved gaps with <b>Verified: Client Reply</b> provenance badges, preserves freelancer manual edits with "
                "<b>User-Edited</b> badges, refuses to confirm vague Hinglish/English replies, and renders a live <b>Before -&gt; After Brief Diff</b>.",
                cell_style,
            ),
        ],
        [
            Paragraph("<b>Improvement 3: Project-Type Profiles, Tone Toggle, Sign-Off Export &amp; Live 20-Case Benchmark</b>", cell_bold),
            Paragraph("<font color='#065F46'><b>Shipped</b></font>", cell_style),
            Paragraph(
                "Built <i>profiles.py</i> (5 profiles: Auto, Web/App, Branding/Design, Video/Reels, Copywriting + smart auto-suggestion chip) "
                "with domain-specific sub-gap blockers and an expanded 140+ English/Hinglish vague-word dictionary; a <b>WhatsApp (Casual) vs. "
                "Email (Formal)</b> tone toggle; instant <b>Markdown (.md)</b> download + backend <b>Client Sign-Off PDF</b> (<b>POST /api/export/pdf</b>) "
                "with quote evidence, provenance tags, and signature block; and an in-app <b>Live 20-Request Benchmark Harness</b> modal (<b>GET /api/benchmark</b>).",
                cell_style,
            ),
        ],
        [
            Paragraph("<b>Bonus Round 2 Fixes (Usability &amp; Reliability)</b>", cell_bold),
            Paragraph("<font color='#065F46'><b>Shipped</b></font>", cell_style),
            Paragraph(
                "Added <b>localStorage session persistence</b> so refreshing never loses manual edits (fixing Round 2’s disclosed stateless limitation), "
                "45s progressive cold-start retry handling, auto-sizing textareas, mobile single-row tabs, and hardened backend security (rate limiting, strict CORS, CSP, payload caps).",
                cell_style,
            ),
        ],
    ]
    story.append(styled_table(imp_rows, [usable_w * 0.25, usable_w * 0.10, usable_w * 0.65]))
    story.append(Spacer(1, 5))

    # SECTION 2: TECHNICAL & IMPLEMENTATION DETAILS
    story.append(Paragraph("2. Technical Architecture &amp; Implementation Details", h1_style))

    tech_rows = [
        [
            Paragraph("Component", header_cell),
            Paragraph("Modules / Endpoints", header_cell),
            Paragraph("Implementation Depth", header_cell),
        ],
        [
            Paragraph("<b>Thread &amp; Quote Engine</b>", cell_bold),
            Paragraph("<i>thread_parser.py</i>, <i>quote_matcher.py</i>", cell_style),
            Paragraph("Auto-detects WhatsApp (`[10:12 AM] Client:`) and labeled threads, builds exact global character offset maps, normalizes curly quotes/dashes/case 1:1, and fuzzy-snaps (>=0.86) back to exact source spans per message.", cell_style),
        ],
        [
            Paragraph("<b>Conflict Detector</b>", cell_bold),
            Paragraph("<i>conflict_detector.py</i>", cell_style),
            Paragraph("Normalizes numeric counts/units, multi-currency amounts (₹/$/€/£ + k/lakh), calendar dates vs. durations, scope-vs-feature clashes, ownership polarity, and revision limits — anchoring every conflict to two verified offsets.", cell_style),
        ],
        [
            Paragraph("<b>Reply &amp; Diff Engine</b>", cell_bold),
            Paragraph("<i>reply_engine.py</i>, <b>POST /api/review/reply</b>", cell_style),
            Paragraph("Runs before/after deterministic audits, merges client replies with `source=client_reply`, preserves freelancer `user_edited` overrides cleanly, and computes readiness deltas + closed blockers.", cell_style),
        ],
        [
            Paragraph("<b>Profiles &amp; Export</b>", cell_bold),
            Paragraph("<i>profiles.py</i>, <i>pdf_exporter.py</i>, <b>POST /api/export/pdf</b>", cell_style),
            Paragraph("Injects discipline-specific blockers (hosting, SVG/AI vectors, 9:16/16:9 aspect ratio &amp; runtime, word count &amp; SEO) and generates client-ready ReportLab Sign-Off PDFs with provenance &amp; signature blocks.", cell_style),
        ],
        [
            Paragraph("<b>Live Benchmark &amp; UI</b>", cell_bold),
            Paragraph("<i>benchmark_suite.py</i>, <b>GET /api/benchmark</b>, React 19 + Vite 6", cell_style),
            Paragraph("Native HTML `&lt;dialog&gt;` modal executes all 20 benchmark cases live against the production engine with category filters, runtime metrics, and zero-unquoted invariant checks.", cell_style),
        ],
        [
            Paragraph("<b>Live AI + Offline Fallback</b>", cell_bold),
            Paragraph("<i>llm_extractor.py</i>, <i>offline_extractor.py</i>", cell_style),
            Paragraph("Production deployment runs live on <b>Groq (`openai/gpt-oss-120b`)</b> + all 4 deterministic code rules (`mode: ai_verified`), with server-side multi-provider support (Groq, Gemini, OpenAI, OpenRouter) and automatic Limited Offline fallback.", cell_style),
        ],
        [
            Paragraph("<b>Security Hardening</b>", cell_bold),
            Paragraph("<i>security.py</i>, <i>main.py</i>, <i>vercel.json</i>", cell_style),
            Paragraph("Bounded-memory per-IP sliding-window rate limiter, 64 KB / 256 KB payload guards, strict CORS, CSP &amp; HSTS headers, `Cache-Control: no-store`, and server-side-only API keys (zero secrets in Git or frontend).", cell_style),
        ],
    ]
    story.append(styled_table(tech_rows, [usable_w * 0.21, usable_w * 0.27, usable_w * 0.52]))
    story.append(Spacer(1, 5))

    # SECTION 3: EXPLANATION OF CHANGES TO ORIGINAL PLAN
    story.append(Paragraph("3. Explanation of Changes Made to the Original Plan", h1_style))
    story.append(
        Paragraph(
            "BriefReady delivered 100% of its Round 1 core concept and all three Round 2-promised improvements. "
            "Three deliberate refinements were made during Round 3 engineering to improve real-world reliability:",
            body_style,
        )
    )
    changes_rows = [
        [
            Paragraph("Adjustment", header_cell),
            Paragraph("Why It Was Made", header_cell),
        ],
        [
            Paragraph("<b>1. Dual Input Modes (Auto-Parsed Paste + Structured Thread Builder)</b>", cell_bold),
            Paragraph("Instead of forcing users to re-type chats one bubble at a time, BriefReady auto-detects pasted WhatsApp/labeled threads AND provides an optional Thread Builder for manual multi-message entry.", cell_style),
        ],
        [
            Paragraph("<b>2. Smart Profile Suggestion Chip alongside Explicit Profile Selector</b>", cell_bold),
            Paragraph("Keeping General (Auto) clean prevents unwanted false-positive blockers on short generic messages, while surfacing a one-click 'Suggested: Video / Branding / Copywriting — Apply' chip whenever discipline keywords appear.", cell_style),
        ],
        [
            Paragraph("<b>3. Added Local Session Auto-Save</b>", cell_bold),
            Paragraph("In Round 2, refreshing the tab cleared manual edits. Adding browser localStorage persistence keeps edits safe across refreshes without requiring user accounts or server-side storage of private client messages.", cell_style),
        ],
    ]
    story.append(styled_table(changes_rows, [usable_w * 0.34, usable_w * 0.66]))
    story.append(Spacer(1, 5))

    # SECTION 4: TESTING NOTES & 20-CASE BENCHMARK PROOF
    story.append(Paragraph("4. Testing Notes &amp; 20-Request Benchmark Verification", h1_style))
    story.append(
        Paragraph(
            "All verification runs automatically via <i>pytest</i> (<b>26 / 26 passing</b> across <i>test_10_messy_requests.py</i>, "
            "<i>test_api.py</i>, and <i>test_round3_features.py</i>) and can also be executed live by any judge inside the web app via "
            "the <b>20-Case Benchmark</b> button in the top navigation bar (<b>20 / 20 passing · 100% · 0 unquoted Confirmed items</b>).",
            body_style,
        )
    )
    test_rows = [
        [
            Paragraph("Suite / Category", header_cell),
            Paragraph("Cases", header_cell),
            Paragraph("Verified Behaviors &amp; Edge Cases", header_cell),
            Paragraph("Result", header_cell),
        ],
        [Paragraph("<b>Core 4-Rule Messy Suite</b>", cell_bold), Paragraph("10 cases", cell_style), Paragraph("Cake shop, Hinglish chat, 3-word edge case, promo video, detailed brief, buzzwords, relative dates, LLM hallucination rejection, LLM mislabeling override, curly-quote/em-dash fuzzy snap", cell_style), Paragraph("<font color='#065F46'><b>10/10 PASS</b></font>", cell_style)],
        [Paragraph("<b>Thread &amp; Conflict Engine</b>", cell_bold), Paragraph("4 cases", cell_style), Paragraph("1-page vs. blog/login/checkout clash, conflicting page counts &amp; budgets, shifting deadlines (25 Feb -&gt; 5 Feb), ownership &amp; revision clashes with exact dual-quote offsets", cell_style), Paragraph("<font color='#065F46'><b>4/4 PASS</b></font>", cell_style)],
        [Paragraph("<b>Stage-2 Reply Closure Loop</b>", cell_bold), Paragraph("2 cases", cell_style), Paragraph("Reply resolves blockers + tags Client Reply provenance + preserves User-Edited overrides; vague Hinglish reply stays Unclear &amp; TBC", cell_style), Paragraph("<font color='#065F46'><b>2/2 PASS</b></font>", cell_style)],
        [Paragraph("<b>Profiles, Slang &amp; Dual Tone</b>", cell_bold), Paragraph("4 cases", cell_style), Paragraph("Branding (SVG/AI &amp; usage rights), Video (9:16/16:9, runtime &amp; footage), Copywriting (word count, tone &amp; SEO), expanded Hinglish slang + Casual/Formal questions", cell_style), Paragraph("<font color='#065F46'><b>4/4 PASS</b></font>", cell_style)],
        [Paragraph("<b>API, Security &amp; PDF Export</b>", cell_bold), Paragraph("16 tests", cell_style), Paragraph("Health/samples/profiles/benchmark endpoints, Sign-Off PDF byte validation, rate limiting (429), strict CORS, payload size cap (413), security headers, Gemini header auth", cell_style), Paragraph("<font color='#065F46'><b>16/16 PASS</b></font>", cell_style)],
    ]
    story.append(styled_table(test_rows, [usable_w * 0.23, usable_w * 0.11, usable_w * 0.53, usable_w * 0.13]))
    story.append(Spacer(1, 5))

    # SECTION 5: PRODUCT ROADMAP & FUTURE DEVELOPMENT PLAN
    story.append(Paragraph("5. Product Roadmap &amp; Future Development Plan", h1_style))
    story.append(
        Paragraph(
            "BriefReady is already usable end-to-end as a zero-signup, privacy-first freelancer workbench. "
            "The post-hackathon roadmap focuses on deeper workflow integration, team scale, and multi-language reach:",
            body_style,
        )
    )
    roadmap_rows = [
        [
            Paragraph("Phase", header_cell),
            Paragraph("Planned Capabilities", header_cell),
            Paragraph("User &amp; Business Impact", header_cell),
        ],
        [
            Paragraph("<b>Phase 1 (Near-Term: 1–2 Months)</b>", cell_bold),
            Paragraph("Chrome Extension for WhatsApp Web &amp; Gmail (1-click “Audit in BriefReady” directly inside client chats); shareable read-only Client Approval Links with timestamped digital sign-off; expanded Hinglish + Marathi/Tamil/Spanish vague-word packs.", cell_style),
            Paragraph("Eliminates copy-pasting from WhatsApp/email and lets clients approve briefs with one click from their phone.", cell_style),
        ],
        [
            Paragraph("<b>Phase 2 (Mid-Term: 3–6 Months)</b>", cell_bold),
            Paragraph("Optional encrypted user accounts &amp; Project History Vault (keeping zero-signup guest mode available); custom agency audit profiles &amp; reusable question templates; automatic Scope-Change Delta alerts when mid-project messages exceed signed briefs.", cell_style),
            Paragraph("Turns BriefReady from a pre-quote auditor into an end-to-end scope-creep shield for agencies and repeat clients.", cell_style),
        ],
        [
            Paragraph("<b>Phase 3 (Scale: 6–12 Months)</b>", cell_bold),
            Paragraph("Integrations with Notion, Linear, Trello, and Jira (1-click export of verified deliverables checklist into tasks); quote/effort estimation ranges anchored to confirmed scope; Redis-backed distributed rate limiting and team billing.", cell_style),
            Paragraph("Connects verified client agreements directly into delivery tools and unlocks SaaS monetization for studios.", cell_style),
        ],
    ]
    story.append(styled_table(roadmap_rows, [usable_w * 0.21, usable_w * 0.48, usable_w * 0.31]))
    story.append(Spacer(1, 5))

    # SECTION 6: TEAM CONTRIBUTIONS
    contrib_heading = Paragraph("6. Team Member Contributions", h1_style)
    contrib_rows = [
        [
            Paragraph("Member", header_cell),
            Paragraph("Role", header_cell),
            Paragraph("Completed Contributions (Rounds 1–3)", header_cell),
        ],
        [
            Paragraph("<b>Shruti Mishra</b>", cell_bold),
            Paragraph("Solo Developer &amp; Team Leader (Team StackUp)", cell_style),
            Paragraph("Full-stack product design, deterministic Python verification engine (Quote/Vague/Value/Blank rules), multi-message thread parser &amp; conflict detector, Stage-2 client reply diff engine, 5 discipline audit profiles, ReportLab Sign-Off PDF exporter, React 19 split-screen UI, 26-test pytest &amp; 20-case live benchmark harness, security hardening, and Vercel + Render deployment.", cell_style),
        ],
    ]
    story.append(KeepTogether([contrib_heading, styled_table(contrib_rows, [usable_w * 0.20, usable_w * 0.24, usable_w * 0.56])]))

    def draw_footer(canvas, doc_obj):
        canvas.saveState()
        canvas.setStrokeColor(BORDER)
        canvas.setLineWidth(0.5)
        canvas.line(17 * mm, 11.5 * mm, A4[0] - 17 * mm, 11.5 * mm)
        canvas.setFont("Helvetica", 7.8)
        canvas.setFillColor(MUTED)
        canvas.drawCentredString(
            A4[0] / 2,
            7.5 * mm,
            f"BriefReady  |  Round 3 Final Submission  |  Shruti Mishra (Team StackUp)  |  Page {doc_obj.page}",
        )
        canvas.restoreState()

    doc.build(story, onFirstPage=draw_footer, onLaterPages=draw_footer)
    print(f"Generated PDF: {output_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate BriefReady Round 3 Final Submission PDF.")
    parser.add_argument(
        "--live-url",
        default="https://trybriefready.vercel.app",
        help="Final live working project URL",
    )
    parser.add_argument(
        "--repo-url",
        default="https://github.com/shrutimishra1029/BriefReady",
        help="GitHub source-code repository URL",
    )
    parser.add_argument(
        "--out",
        default=str(Path(__file__).resolve().parent / "BriefReady_Round3_Submission.pdf"),
        help="Output PDF file path",
    )
    args = parser.parse_args()
    build_pdf(Path(args.out), args.live_url, args.repo_url)


if __name__ == "__main__":
    main()
