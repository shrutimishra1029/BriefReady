from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

from .models import (
    ItemStatus,
    ProfileInfo,
    ProjectProfileId,
    SlotId,
    ValidatedItem,
)

PROFILES: dict[ProjectProfileId, ProfileInfo] = {
    ProjectProfileId.AUTO: ProfileInfo(
        id=ProjectProfileId.AUTO,
        label="General (Auto)",
        short_label="Auto",
        description="Core 7-slot audit applicable to any freelance project.",
        extra_checks=["Universal 7-slot verification", "Content ownership & online payment sub-gaps"],
    ),
    ProjectProfileId.WEB_APP: ProfileInfo(
        id=ProjectProfileId.WEB_APP,
        label="Web / App",
        short_label="Web / App",
        description="Adds hosting/domain ownership, payment flow, and responsive/CMS handover checks.",
        extra_checks=[
            "Hosting & domain ownership",
            "Payment gateway & order management",
            "Mobile responsiveness / browser support",
        ],
    ),
    ProjectProfileId.BRANDING: ProfileInfo(
        id=ProjectProfileId.BRANDING,
        label="Branding / Design",
        short_label="Branding",
        description="Checks vector/source formats (SVG/AI/Figma), concept counts, and commercial usage rights.",
        extra_checks=[
            "Vector & editable source file handover (SVG, AI, Figma)",
            "Brand color/font rules & references",
            "Commercial usage / ownership rights",
        ],
    ),
    ProjectProfileId.VIDEO: ProfileInfo(
        id=ProjectProfileId.VIDEO,
        label="Video / Reels",
        short_label="Video",
        description="Checks aspect ratio (9:16 vs 16:9), target runtime, raw footage ownership, and captions/music rights.",
        extra_checks=[
            "Aspect ratio & resolution (9:16 vertical vs 16:9, 1080p/4K)",
            "Target runtime / duration",
            "Raw footage, voiceover & music licensing ownership",
        ],
    ),
    ProjectProfileId.COPYWRITING: ProfileInfo(
        id=ProjectProfileId.COPYWRITING,
        label="Copywriting",
        short_label="Copywriting",
        description="Checks word/page count per piece, target audience & brand tone, and SEO keyword brief.",
        extra_checks=[
            "Word count / length per deliverable",
            "Target audience & brand voice/tone",
            "SEO keywords & reference material ownership",
        ],
    ),
}

PROFILE_LIST: list[ProfileInfo] = [
    PROFILES[ProjectProfileId.AUTO],
    PROFILES[ProjectProfileId.WEB_APP],
    PROFILES[ProjectProfileId.BRANDING],
    PROFILES[ProjectProfileId.VIDEO],
    PROFILES[ProjectProfileId.COPYWRITING],
]


# Keyword detectors for suggesting the best discipline profile
_DOMAIN_HINTS: dict[ProjectProfileId, re.Pattern[str]] = {
    ProjectProfileId.VIDEO: re.compile(
        r"\b(video|reel|reels|youtube|shorts|promo video|explainer|footage|captions|subtitles|1080p|4k|voiceover|editing|motion graphics)\b",
        re.IGNORECASE,
    ),
    ProjectProfileId.BRANDING: re.compile(
        r"\b(logo|brand identity|branding|brand kit|packaging|poster|flyer|brochure|pitch deck|brand guidelines|typography|palette|mascot)\b",
        re.IGNORECASE,
    ),
    ProjectProfileId.COPYWRITING: re.compile(
        r"\b(copywriting|blog posts?|articles?|website copy|product descriptions?|email sequence|newsletter copy|ad copy|scriptwriting|landing page copy|seo copy)\b",
        re.IGNORECASE,
    ),
    ProjectProfileId.WEB_APP: re.compile(
        r"\b(website|web\s*app|landing page|shopify|wordpress|webflow|mobile app|ios app|android app|e-?commerce|online ordering|dashboard|saas|portal|react)\b",
        re.IGNORECASE,
    ),
}


def suggest_profile(text: str) -> Optional[ProjectProfileId]:
    """Detect the best-matching discipline profile for a message."""
    if not text:
        return None
    scores: list[tuple[int, ProjectProfileId]] = []
    for pid, pattern in _DOMAIN_HINTS.items():
        hits = len(pattern.findall(text))
        if hits > 0:
            scores.append((hits, pid))
    if not scores:
        return None
    scores.sort(key=lambda x: x[0], reverse=True)
    return scores[0][1]


@dataclass(frozen=True)
class ProfileSubGap:
    slot: SlotId
    summary: str
    rule_note: str
    is_blocker: bool
    blocker_label: str
    casual_question: str
    formal_question: str
    reason: str


# Domain-specific check regexes
_HOSTING_DOMAIN_RE = re.compile(
    r"\b(hosting|domain|server|deploy|deployment|vercel|netlify|render|aws|cpanel|godaddy|shopify|webflow|wordpress)\b",
    re.IGNORECASE,
)
_VECTOR_SOURCE_RE = re.compile(
    r"\b(svg|eps|ai\s+file|adobe illustrator|vector|figma|source\s+files?|editable\s+files?|print-ready|cmyk|pdf\s*\+\s*png|svg\s*\+\s*png)\b",
    re.IGNORECASE,
)
_USAGE_RIGHTS_RE = re.compile(
    r"\b(usage\s+rights|commercial\s+rights|copyright|full\s+ownership|trademark|exclusiv|ip\s+transfer|licensing)\b",
    re.IGNORECASE,
)
_ASPECT_RATIO_RE = re.compile(
    r"\b(9:16|16:9|1:1|4:5|vertical|horizontal|landscape|portrait|square|reels\s+format|youtube\s+format|1080p|4k)\b",
    re.IGNORECASE,
)
_VIDEO_DURATION_RE = re.compile(
    r"\b(?:\d+\s*[-]?\s*(?:sec|secs|second|seconds|min|mins|minute|minutes)|30s|60s|15s|45s|90s)\b",
    re.IGNORECASE,
)
_FOOTAGE_ASSET_RE = re.compile(
    r"\b(raw\s+footage|footage|clips?|stock\s+video|voiceover|vo\b|script|music\s+license|licensed\s+music|audio\s+track)\b",
    re.IGNORECASE,
)
_WORD_COUNT_RE = re.compile(
    r"\b(?:\d[\d,]*\s*[-]?\s*(?:words?|chars?|characters?)|word\s+count|long-form|short-form|\d+\s+pages?\s+of\s+copy)\b",
    re.IGNORECASE,
)
_AUDIENCE_TONE_RE = re.compile(
    r"\b(target\s+audience|audience|tone\s+of\s+voice|brand\s+voice|formal\s+tone|casual\s+tone|conversational(?:\s+tone)?|persona|icp)\b",
    re.IGNORECASE,
)
_SEO_BRIEF_RE = re.compile(
    r"\b(seo|keywords?|meta\s+description|search\s+intent|content\s+brief|outline|cms|google\s+docs?)\b",
    re.IGNORECASE,
)


def detect_profile_sub_gaps(
    profile: ProjectProfileId,
    original_text: str,
    validated_items: list[ValidatedItem],
) -> list[ProfileSubGap]:
    """
    Return discipline-specific sub-gap blockers when an explicit Project-Type Profile
    is active. Keeps `ProjectProfileId.AUTO` clean for universal baseline behavior.
    """
    if profile == ProjectProfileId.AUTO:
        return []

    gaps: list[ProfileSubGap] = []
    confirmed_slots = {i.slot for i in validated_items if i.status == ItemStatus.CONFIRMED}
    all_slots_present = {i.slot for i in validated_items}

    if profile == ProjectProfileId.WEB_APP:
        if not _HOSTING_DOMAIN_RE.search(original_text) and SlotId.RESPONSIBILITIES in all_slots_present:
            gaps.append(
                ProfileSubGap(
                    slot=SlotId.RESPONSIBILITIES,
                    summary="Hosting and domain setup ownership is unstated (Web/App profile).",
                    rule_note="Web/App profile: hosting/domain ownership should be explicit before quoting.",
                    is_blocker=True,
                    blocker_label="hosting & domain",
                    casual_question="Do you already have a domain & hosting, or should I set those up for you too?",
                    formal_question="Could you confirm whether you already have domain and hosting arranged, or if deployment and hosting setup should be included in the quote?",
                    reason="Web/App profile requires hosting & domain ownership clarity.",
                )
            )

    elif profile == ProjectProfileId.BRANDING:
        if not _VECTOR_SOURCE_RE.search(original_text):
            gaps.append(
                ProfileSubGap(
                    slot=SlotId.FEATURES_SPECS,
                    summary="Final deliverable file formats unstated — e.g. SVG, PNG, PDF, Figma/AI source files (Branding profile).",
                    rule_note="Branding profile: vector & editable source file expectations are unstated.",
                    is_blocker=True,
                    blocker_label="vector/source formats",
                    casual_question="Which final files do you need — just PNG/PDF or editable vector files (SVG, AI, Figma) too?",
                    formal_question="Could you specify the required final deliverable formats (e.g., print-ready PDF, PNG, SVG, and editable AI/Figma source files)?",
                    reason="Branding profile checks vector/source file handover.",
                )
            )
        if not _USAGE_RIGHTS_RE.search(original_text) and SlotId.DEFINITION_OF_DONE in all_slots_present:
            gaps.append(
                ProfileSubGap(
                    slot=SlotId.DEFINITION_OF_DONE,
                    summary="Commercial usage rights & source-file ownership terms unstated (Branding profile).",
                    rule_note="Branding profile: commercial usage/IP transfer terms are unstated.",
                    is_blocker=False,
                    blocker_label="usage rights",
                    casual_question="Will this be used for commercial print/merch as well, and do you need full copyright transfer on final payment?",
                    formal_question="Please confirm the intended commercial usage rights and whether full IP transfer upon final payment should be included in the agreement.",
                    reason="Branding profile checks commercial usage rights.",
                )
            )

    elif profile == ProjectProfileId.VIDEO:
        if not _ASPECT_RATIO_RE.search(original_text):
            gaps.append(
                ProfileSubGap(
                    slot=SlotId.FEATURES_SPECS,
                    summary="Video aspect ratio & resolution unstated — e.g. 9:16 vertical Reels vs 16:9 YouTube, 1080p/4K (Video profile).",
                    rule_note="Video profile: aspect ratio and resolution are unstated.",
                    is_blocker=True,
                    blocker_label="aspect ratio & resolution",
                    casual_question="What format do you need — vertical 9:16 (Reels/Shorts) or horizontal 16:9 (YouTube), and 1080p or 4K?",
                    formal_question="Could you confirm the required aspect ratio (e.g., 9:16 vertical or 16:9 landscape) and export resolution (1080p vs. 4K)?",
                    reason="Video profile requires aspect ratio and resolution before editing.",
                )
            )
        if not _VIDEO_DURATION_RE.search(original_text):
            gaps.append(
                ProfileSubGap(
                    slot=SlotId.DELIVERABLES_SCOPE,
                    summary="Target video runtime/duration is unstated — e.g. 30s, 60s, or 3 min (Video profile).",
                    rule_note="Video profile: target video runtime is unstated.",
                    is_blocker=True,
                    blocker_label="video runtime",
                    casual_question="Roughly how long should the final video be (e.g. 30 sec, 60 sec, or 2–3 mins)?",
                    formal_question="What is the expected runtime/duration for each video deliverable?",
                    reason="Video profile requires target runtime to estimate editing effort.",
                )
            )
        if not _FOOTAGE_ASSET_RE.search(original_text) and SlotId.RESPONSIBILITIES not in confirmed_slots:
            gaps.append(
                ProfileSubGap(
                    slot=SlotId.RESPONSIBILITIES,
                    summary="Raw footage, script, voiceover, and music licensing ownership is unstated (Video profile).",
                    rule_note="Video profile: raw footage and licensed audio ownership is unstated.",
                    is_blocker=True,
                    blocker_label="raw footage & audio",
                    casual_question="Will you send the raw footage, script, and voiceover, or should I source stock clips and licensed music?",
                    formal_question="Please confirm who will supply the raw footage, script, voiceover, and licensed background music.",
                    reason="Video profile requires raw footage & audio licensing ownership.",
                )
            )

    elif profile == ProjectProfileId.COPYWRITING:
        if not _WORD_COUNT_RE.search(original_text):
            gaps.append(
                ProfileSubGap(
                    slot=SlotId.DELIVERABLES_SCOPE,
                    summary="Target word count or length per piece is unstated (Copywriting profile).",
                    rule_note="Copywriting profile: word count per piece is unstated.",
                    is_blocker=True,
                    blocker_label="word count",
                    casual_question="About how many words per piece are you looking for (e.g. 500, 1,000, or short web sections)?",
                    formal_question="Could you specify the target word count or length range for each copywriting deliverable?",
                    reason="Copywriting profile requires word count to quote accurately.",
                )
            )
        if not _AUDIENCE_TONE_RE.search(original_text):
            gaps.append(
                ProfileSubGap(
                    slot=SlotId.FEATURES_SPECS,
                    summary="Target audience and brand voice/tone are unstated (Copywriting profile).",
                    rule_note="Copywriting profile: audience and tone of voice are unstated.",
                    is_blocker=True,
                    blocker_label="audience & tone",
                    casual_question="Who are we writing for, and what tone fits your brand (casual, witty, or formal)?",
                    formal_question="Could you share your target audience profile and preferred brand voice/tone guidelines?",
                    reason="Copywriting profile requires audience and tone clarity.",
                )
            )
        if not _SEO_BRIEF_RE.search(original_text):
            gaps.append(
                ProfileSubGap(
                    slot=SlotId.CONSTRAINTS_BUDGET,
                    summary="SEO keywords, reference brief, or handover format (Google Docs/CMS) unstated (Copywriting profile).",
                    rule_note="Copywriting profile: SEO keyword requirements or delivery format unstated.",
                    is_blocker=False,
                    blocker_label="SEO brief",
                    casual_question="Do you have SEO keywords or a reference doc to follow, and should I deliver in Google Docs?",
                    formal_question="Will you provide target SEO keywords or a content brief, and what delivery format do you prefer (e.g., Google Docs or direct CMS upload)?",
                    reason="Copywriting profile checks SEO keywords & handover format.",
                )
            )

    return gaps
