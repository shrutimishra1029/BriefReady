from __future__ import annotations

import re

# Curated English and Hinglish/regional vague words & phrases that cannot be
# treated as concrete, unambiguous specifications without client clarification.
ENGLISH_VAGUE_TERMS: list[str] = [
    # Timeline vagueness
    "asap",
    "a.s.a.p",
    "quickly",
    "quick",
    "fast",
    "soon",
    "soonish",
    "urgent",
    "urgently",
    "immediately",
    "right away",
    "at the earliest",
    "earliest",
    "rush",
    "sometime",
    "whenever",
    "in a bit",
    "as soon as possible",
    "no rush",
    "shortly",
    "in a couple days",
    "soon enough",
    # Style / design / UX / content vagueness
    "modern",
    "simple",
    "clean",
    "minimal",
    "minimalist",
    "sleek",
    "stylish",
    "aesthetic",
    "nice",
    "good",
    "great",
    "cool",
    "professional",
    "premium",
    "attractive",
    "catchy",
    "user-friendly",
    "user friendly",
    "easy to use",
    "intuitive",
    "fresh",
    "trendy",
    "classy",
    "elegant",
    "impressive",
    "high-end",
    "high end",
    "high quality",
    "high-quality",
    "top-notch",
    "polished",
    "smooth",
    "awesome",
    "amazing",
    "decent",
    "eye-catching",
    "eye catchy",
    "vibrant",
    "creative",
    "unique",
    "viral",
    "engaging",
    "punchy",
    "pop",
    "fancy",
    "world-class",
    "world class",
    "industry standard",
    "next-level",
    "next level",
    "cutting-edge",
    "cutting edge",
    "mind-blowing",
    "luxury",
    "bold",
    "snappy",
    # Scope / budget / deliverable vagueness
    "affordable",
    "cheap",
    "budget-friendly",
    "budget friendly",
    "pocket-friendly",
    "pocket friendly",
    "reasonable",
    "nominal",
    "flexible",
    "decent price",
    "as per market",
    "market rate",
    "full package",
    "complete package",
    "something digital",
    "something nice",
    "something good",
    "a few",
    "few",
    "some",
    "basic",
    "standard",
    "normal",
    "etc",
    "and all",
    "and stuff",
    "like that",
    "similar",
    "everything",
    "whatever works",
    "negotiable",
    "unlimited",
    "open to ideas",
    "use your judgment",
    "up to you",
]

HINGLISH_VAGUE_TERMS: list[str] = [
    # Urgency / timing
    "jaldi",
    "jaldi se",
    "jald",
    "fatafat",
    "turant",
    "abhi",
    "baad mein",
    "baad me",
    "baadmein",
    "aaram se",
    "aram se",
    "kal parso",
    "kuch dino mein",
    "kuch dino me",
    # Budget / pricing
    "sasta",
    "saste mein",
    "saste me",
    "kam budget",
    "kam price",
    "zyada mehenga nahi",
    "jyada mehenga nahi",
    "theek rate",
    "adjust kar lenge",
    "manage kar lenge",
    # Subjective style / quality
    "thoda",
    "thoda sa",
    "thoda bahut",
    "achha",
    "accha",
    "acha",
    "badhiya",
    "badiya",
    "mast",
    "solid",
    "bindaas",
    "bawal",
    "jhakaas",
    "tagda",
    "classy sa",
    "normal sa",
    "simple sa",
    "clean sa",
    "modern sa",
    "theek-thaak",
    "theek thaak",
    "chota mota",
    "chhota mota",
    # Deferral / open-ended scope
    "dekh lenge",
    "dekh lete hain",
    "dekhte hain",
    "kar denge",
    "ho jayega",
    "kuch",
    "kuch bhi",
    "sab kuch",
    "wagerah",
    "wagera",
    "vagerah",
    "aur bhi",
    "jo sahi lage",
    "apne hisaab se",
    "apne hisab se",
]

ALL_VAGUE_TERMS: list[str] = sorted(
    set(ENGLISH_VAGUE_TERMS + HINGLISH_VAGUE_TERMS),
    key=len,
    reverse=True,
)

# Pre-compiled whole-word/phrase patterns
_VAGUE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (term, re.compile(rf"(?<!\w){re.escape(term)}(?!\w)", re.IGNORECASE))
    for term in ALL_VAGUE_TERMS
]


def find_vague_terms(text: str) -> list[str]:
    """Return all distinct vague terms (English + Hinglish) matched in `text`."""
    if not text:
        return []
    found: list[str] = []
    covered_spans: list[tuple[int, int]] = []
    for term, pattern in _VAGUE_PATTERNS:
        for match in pattern.finditer(text):
            start, end = match.span()
            # Avoid double-counting sub-terms already matched inside a longer phrase
            if any(start >= cs and end <= ce for cs, ce in covered_spans):
                continue
            covered_spans.append((start, end))
            if term not in found:
                found.append(term)
    return found


def find_vague_spans(text: str) -> list[tuple[str, int, int, str]]:
    """Return `(term, start, end, original_substring)` for every vague match in `text`."""
    if not text:
        return []
    results: list[tuple[str, int, int, str]] = []
    covered_spans: list[tuple[int, int]] = []
    for term, pattern in _VAGUE_PATTERNS:
        for match in pattern.finditer(text):
            start, end = match.span()
            if any(start >= cs and end <= ce for cs, ce in covered_spans):
                continue
            covered_spans.append((start, end))
            results.append((term, start, end, text[start:end]))
    results.sort(key=lambda item: item[1])
    return results
