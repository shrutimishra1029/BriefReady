from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Literal, Optional

_CHAR_TRANSLATIONS: dict[str, str] = {
    "\u2018": "'",
    "\u2019": "'",
    "\u201a": "'",
    "\u201b": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u201e": '"',
    "\u2013": "-",
    "\u2014": "-",
    "\u2212": "-",
    "\u00a0": " ",
}

FUZZY_SIMILARITY_THRESHOLD = 0.86


@dataclass(frozen=True)
class QuoteMatch:
    quote: str
    start: int
    end: int
    match_type: Literal["exact", "fuzzy"]
    similarity: float


def _normalize_with_map(text: str) -> tuple[str, list[int]]:
    """
    Normalize spacing, quotation marks, dashes, and case while keeping a 1:1
    index map from every normalized character back to its original character index.
    """
    norm_chars: list[str] = []
    index_map: list[int] = []
    in_space = False

    for idx, ch in enumerate(text):
        ch = _CHAR_TRANSLATIONS.get(ch, ch)
        if ch.isspace():
            if not norm_chars:
                continue  # skip leading whitespace
            if not in_space:
                norm_chars.append(" ")
                index_map.append(idx)
                in_space = True
        else:
            norm_chars.append(ch.lower())
            index_map.append(idx)
            in_space = False

    # Strip trailing space if any
    if norm_chars and norm_chars[-1] == " ":
        norm_chars.pop()
        index_map.pop()

    return "".join(norm_chars), index_map


def _normalize_plain(text: str) -> str:
    norm, _ = _normalize_with_map(text)
    return norm


def _strip_surrounding_quotes(quote: str) -> str:
    q = quote.strip()
    if len(q) >= 2 and q[0] in ('"', "'", "\u201c", "\u2018") and q[-1] in ('"', "'", "\u201d", "\u2019"):
        q = q[1:-1].strip()
    return q


def _find_all_occurrences(haystack: str, needle: str) -> list[int]:
    positions: list[int] = []
    start = 0
    while True:
        idx = haystack.find(needle, start)
        if idx == -1:
            break
        positions.append(idx)
        start = idx + 1
    return positions


def match_quote_in_text(
    original_text: str,
    proposed_quote: str,
    used_spans: Optional[set[tuple[int, int]]] = None,
    fuzzy_threshold: float = FUZZY_SIMILARITY_THRESHOLD,
) -> Optional[QuoteMatch]:
    """
    Rule 1 (Quote rule):
    1. Normalize spacing, curly quotes, dashes, and letter case on both sides.
    2. Find exact match in the original text and compute exact start/end offsets in code.
    3. If no exact match exists, allow a high-threshold fuzzy match over token windows
       and snap back to the real substring in `original_text`.
    4. Reject anything below the threshold by returning None.
    """
    if not original_text or not proposed_quote:
        return None

    cleaned = _strip_surrounding_quotes(proposed_quote)
    norm_quote = _normalize_plain(cleaned)
    if not norm_quote or len(norm_quote) < 2:
        return None

    norm_orig, idx_map = _normalize_with_map(original_text)
    if not norm_orig:
        return None

    used = used_spans or set()

    # Step 1: Exact normalized substring search
    exact_hits = _find_all_occurrences(norm_orig, norm_quote)
    if exact_hits:
        chosen_pos = exact_hits[0]
        for pos in exact_hits:
            orig_start = idx_map[pos]
            orig_end = idx_map[pos + len(norm_quote) - 1] + 1
            if (orig_start, orig_end) not in used:
                chosen_pos = pos
                break
        orig_start = idx_map[chosen_pos]
        orig_end = idx_map[chosen_pos + len(norm_quote) - 1] + 1
        return QuoteMatch(
            quote=original_text[orig_start:orig_end],
            start=orig_start,
            end=orig_end,
            match_type="exact",
            similarity=1.0,
        )

    # Step 2: Strip outer punctuation from proposed quote and try exact match again
    stripped_punct = norm_quote.strip(".,;:!?()[]{}")
    if stripped_punct and stripped_punct != norm_quote and len(stripped_punct) >= 2:
        exact_hits = _find_all_occurrences(norm_orig, stripped_punct)
        if exact_hits:
            pos = exact_hits[0]
            orig_start = idx_map[pos]
            orig_end = idx_map[pos + len(stripped_punct) - 1] + 1
            return QuoteMatch(
                quote=original_text[orig_start:orig_end],
                start=orig_start,
                end=orig_end,
                match_type="exact",
                similarity=1.0,
            )

    # Step 3: High-threshold fuzzy fallback over token windows in original_text
    # Only allow fuzzy matching for quotes with >= 4 characters to prevent false positives
    if len(norm_quote) < 4:
        return None

    tokens = [
        (m.start(), m.end())
        for m in re.finditer(r"[^\s\u2013\u2014()\[\]{}\"'\u201c\u201d]+", original_text)
    ]
    if not tokens:
        return None

    quote_word_count = max(1, len(norm_quote.split()))
    min_win = max(1, quote_word_count - 1)
    max_win = min(len(tokens), quote_word_count + 2)

    best_ratio = 0.0
    best_span: Optional[tuple[int, int]] = None

    for win_size in range(min_win, max_win + 1):
        for i in range(0, len(tokens) - win_size + 1):
            span_start = tokens[i][0]
            span_end = tokens[i + win_size - 1][1]
            candidate_raw = original_text[span_start:span_end]
            # Trim trailing sentence punctuation on window boundary for fair comparison
            trimmed = candidate_raw.rstrip(".,;:!?")
            if trimmed:
                span_end = span_start + len(trimmed)
                candidate_raw = trimmed
            candidate_norm = _normalize_plain(candidate_raw)
            if not candidate_norm:
                continue
            ratio = SequenceMatcher(None, norm_quote, candidate_norm).ratio()
            if ratio > best_ratio:
                best_ratio = ratio
                best_span = (span_start, span_end)

    if best_span and best_ratio >= fuzzy_threshold:
        s, e = best_span
        return QuoteMatch(
            quote=original_text[s:e],
            start=s,
            end=e,
            match_type="fuzzy",
            similarity=round(best_ratio, 3),
        )

    return None
