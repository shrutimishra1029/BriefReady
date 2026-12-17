from __future__ import annotations

import re
from typing import Optional

from .models import SourceOrigin, ThreadMessage, ThreadMessageInput

# Patterns that identify individual messages inside a pasted WhatsApp / email / chat thread
_WHATSAPP_BRACKET_LINE = re.compile(
    r"^\[(?P<ts>[^\]]{3,32})\]\s*(?P<sender>[^:\n]{1,40}):\s*(?P<body>.+)$"
)
_WHATSAPP_DASH_LINE = re.compile(
    r"^(?P<ts>(?:\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?,?\s*)?\d{1,2}:\d{2}(?:\s*[APap][Mm])?)\s*[-–—]\s*(?P<sender>[^:\n]{1,40}):\s*(?P<body>.+)$"
)
_LABELED_MSG_LINE = re.compile(
    r"^(?P<sender>(?:Message|Msg|Email|Client|Reply|Follow-?up|Part)\s*\d*|Client|Founder|Manager|Buyer)(?:\s*\((?P<ts>[^)]{2,30})\))?:\s*(?P<body>.+)$",
    re.IGNORECASE,
)


def _match_thread_header(line: str) -> Optional[tuple[str, Optional[str], str]]:
    """Return `(sender, timestamp, body)` if a line begins a distinct thread message."""
    stripped = line.strip()
    if not stripped:
        return None
    for pattern in (_WHATSAPP_BRACKET_LINE, _WHATSAPP_DASH_LINE, _LABELED_MSG_LINE):
        m = pattern.match(stripped)
        if m:
            sender = m.group("sender").strip()
            ts = m.group("ts").strip() if m.groupdict().get("ts") else None
            body = m.group("body").strip()
            return sender, ts, body
    return None


def parse_raw_thread(raw_text: str) -> list[ThreadMessageInput]:
    """
    Detect whether `raw_text` is a multi-message thread (WhatsApp export, timestamped
    chat, or labeled `Message 1:` / `Client:` lines). If fewer than 2 message headers
    exist, return a single ThreadMessageInput preserving the text verbatim.
    """
    cleaned = raw_text.strip()
    if not cleaned:
        return []

    lines = cleaned.splitlines()
    header_matches: list[tuple[int, str, Optional[str], str]] = []
    for idx, line in enumerate(lines):
        parsed = _match_thread_header(line)
        if parsed is not None:
            header_matches.append((idx, parsed[0], parsed[1], parsed[2]))

    if len(header_matches) < 2:
        return [ThreadMessageInput(sender="Client", timestamp=None, text=cleaned, source="initial_message")]

    # Group continuation lines into each message
    messages: list[ThreadMessageInput] = []
    for pos, (line_idx, sender, ts, first_body) in enumerate(header_matches):
        next_line_idx = header_matches[pos + 1][0] if pos + 1 < len(header_matches) else len(lines)
        extra_lines = [l.strip() for l in lines[line_idx + 1 : next_line_idx] if l.strip()]
        full_body = "\n".join([first_body, *extra_lines]).strip()
        if not full_body:
            continue
        is_reply = bool(re.match(r"^(?:client\s+)?reply\b", sender, re.IGNORECASE))
        source: SourceOrigin = "client_reply" if is_reply else "initial_message"
        messages.append(
            ThreadMessageInput(
                sender=sender,
                timestamp=ts,
                text=full_body,
                source=source,
            )
        )

    if len(messages) < 2:
        return [ThreadMessageInput(sender="Client", timestamp=None, text=cleaned, source="initial_message")]

    return messages


def build_thread_context(
    raw_message: str = "",
    explicit_messages: Optional[list[ThreadMessageInput]] = None,
) -> tuple[str, list[ThreadMessage]]:
    """
    Build the canonical combined `original_text` and exact character-offset map for
    every message in the thread. Single messages preserve `raw_message.strip()` byte-for-byte.
    """
    if explicit_messages:
        inputs = [m for m in explicit_messages if m.text.strip()]
    else:
        inputs = parse_raw_thread(raw_message)

    if not inputs:
        return "", []

    # Single-message fast path: preserve exact original string with zero extra wrappers
    if len(inputs) == 1 and not explicit_messages:
        single = inputs[0]
        text = single.text.strip()
        msg = ThreadMessage(
            id="msg-1",
            index=1,
            sender=single.sender,
            timestamp=single.timestamp,
            text=text,
            source=single.source,
            offset_start=0,
            offset_end=len(text),
        )
        return text, [msg]

    parts: list[str] = []
    structured: list[ThreadMessage] = []
    cursor = 0
    initial_counter = 0
    reply_counter = 0

    for item in inputs:
        body = item.text.strip()
        if not body:
            continue
        if parts:
            sep = "\n\n"
            parts.append(sep)
            cursor += len(sep)

        if item.source == "client_reply":
            reply_counter += 1
            msg_id = f"reply-{reply_counter}"
            idx_num = reply_counter
        else:
            initial_counter += 1
            msg_id = f"msg-{initial_counter}"
            idx_num = initial_counter

        start = cursor
        parts.append(body)
        cursor += len(body)
        end = cursor

        structured.append(
            ThreadMessage(
                id=msg_id,
                index=idx_num,
                sender=item.sender.strip() or ("Client Reply" if item.source == "client_reply" else "Client"),
                timestamp=item.timestamp.strip() if item.timestamp else None,
                text=body,
                source=item.source,
                offset_start=start,
                offset_end=end,
            )
        )

    return "".join(parts), structured


def locate_message_for_span(
    messages: list[ThreadMessage],
    start: Optional[int],
    end: Optional[int],
) -> Optional[ThreadMessage]:
    """Return the `ThreadMessage` that owns character span `[start, end)`."""
    if start is None or end is None or not messages:
        return messages[0] if messages else None
    for msg in messages:
        if start >= msg.offset_start and end <= msg.offset_end:
            return msg
    # Fallback: pick message with largest overlap
    best_msg = messages[0]
    best_overlap = -1
    for msg in messages:
        overlap = max(0, min(end, msg.offset_end) - max(start, msg.offset_start))
        if overlap > best_overlap:
            best_overlap = overlap
            best_msg = msg
    return best_msg
