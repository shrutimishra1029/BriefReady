import { useEffect, useMemo, useRef } from 'react';

/**
 * Splits a text slice (offset by `baseOffset`) into exact, lossless segments so
 * overlapping, adjacent, or conflict highlights never alter a single character.
 */
function buildHighlightSegments(text, baseOffset, items, conflictSpans) {
  const sliceEnd = baseOffset + text.length;
  const spans = [];

  for (const item of items) {
    if (
      (item.status === 'confirmed' || item.status === 'unclear') &&
      typeof item.start === 'number' &&
      typeof item.end === 'number' &&
      item.start < sliceEnd &&
      item.end > baseOffset
    ) {
      const localStart = Math.max(0, item.start - baseOffset);
      const localEnd = Math.min(text.length, item.end - baseOffset);
      if (localStart < localEnd) {
        spans.push({
          id: item.id,
          status: item.status,
          summary: item.summary,
          start: localStart,
          end: localEnd,
          isConflict: false,
        });
      }
    }
  }

  for (const cSpan of conflictSpans) {
    if (cSpan.start < sliceEnd && cSpan.end > baseOffset) {
      const localStart = Math.max(0, cSpan.start - baseOffset);
      const localEnd = Math.min(text.length, cSpan.end - baseOffset);
      if (localStart < localEnd) {
        spans.push({
          id: cSpan.conflictId,
          status: 'conflict',
          summary: cSpan.title,
          start: localStart,
          end: localEnd,
          isConflict: true,
          side: cSpan.side,
        });
      }
    }
  }

  if (spans.length === 0) {
    return [{ start: 0, end: text.length, text, spans: [] }];
  }

  const boundarySet = new Set([0, text.length]);
  for (const s of spans) {
    boundarySet.add(s.start);
    boundarySet.add(s.end);
  }
  const boundaries = Array.from(boundarySet).sort((a, b) => a - b);

  const segments = [];
  for (let i = 0; i < boundaries.length - 1; i += 1) {
    const start = boundaries[i];
    const end = boundaries[i + 1];
    if (start === end) continue;
    const covering = spans.filter((s) => s.start <= start && s.end >= end);
    segments.push({
      start,
      end,
      text: text.slice(start, end),
      spans: covering,
    });
  }
  return segments;
}

export default function OriginalMessagePane({
  originalText,
  messages = [],
  items,
  conflicts = [],
  readiness,
  activeItemId,
  activeConflictId,
  scrollTrigger,
  onSelectItem,
  onSelectConflict,
  onFilterFromSummary,
}) {
  const markRefs = useRef(new Map());
  const conflictRefs = useRef(new Map());

  const conflictSpans = useMemo(() => {
    const out = [];
    for (const c of conflicts) {
      out.push({
        conflictId: c.id,
        title: c.title,
        start: c.start_a,
        end: c.end_a,
        side: 'a',
      });
      out.push({
        conflictId: c.id,
        title: c.title,
        start: c.start_b,
        end: c.end_b,
        side: 'b',
      });
    }
    return out;
  }, [conflicts]);

  const effectiveMessages = useMemo(() => {
    if (messages && messages.length > 0) return messages;
    return [
      {
        id: 'msg-1',
        index: 1,
        sender: 'Client',
        timestamp: null,
        text: originalText,
        source: 'initial_message',
        offset_start: 0,
        offset_end: originalText.length,
      },
    ];
  }, [messages, originalText]);

  const isMultiMessage = effectiveMessages.length > 1;

  useEffect(() => {
    if (activeConflictId) {
      const node = conflictRefs.current.get(activeConflictId);
      if (node) {
        node.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
      return;
    }
    if (!activeItemId) return;
    const node = markRefs.current.get(activeItemId);
    if (node) {
      node.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  }, [activeItemId, activeConflictId, scrollTrigger]);

  const assignedItemAnchors = new Set();
  const assignedConflictAnchors = new Set();

  function renderHighlightedText(text, baseOffset) {
    const segments = buildHighlightSegments(text, baseOffset, items, conflictSpans);
    return segments.map((seg, index) => {
      if (seg.spans.length === 0) {
        return <span key={index}>{seg.text}</span>;
      }

      const activeConflictInside = activeConflictId
        ? seg.spans.find((s) => s.isConflict && s.id === activeConflictId)
        : null;
      const activeItemInside = activeItemId
        ? seg.spans.find((s) => !s.isConflict && s.id === activeItemId)
        : null;
      const anyConflict = seg.spans.find((s) => s.isConflict);

      const primary =
        activeConflictInside ||
        activeItemInside ||
        anyConflict ||
        seg.spans.find((s) => s.status === 'unclear') ||
        seg.spans[0];

      const isActive = Boolean(activeConflictInside || activeItemInside);

      const itemAnchorIds = seg.spans
        .filter((s) => !s.isConflict)
        .map((s) => s.id)
        .filter((id) => {
          if (assignedItemAnchors.has(id)) return false;
          assignedItemAnchors.add(id);
          return true;
        });

      const conflictAnchorIds = seg.spans
        .filter((s) => s.isConflict)
        .map((s) => s.id)
        .filter((id) => {
          if (assignedConflictAnchors.has(id)) return false;
          assignedConflictAnchors.add(id);
          return true;
        });

      const statusLabel =
        primary.status === 'conflict'
          ? 'Conflict'
          : primary.status === 'confirmed'
            ? 'Confirmed'
            : 'Unclear';

      return (
        <mark
          key={index}
          ref={(el) => {
            for (const id of itemAnchorIds) {
              if (el) markRefs.current.set(id, el);
              else markRefs.current.delete(id);
            }
            for (const cid of conflictAnchorIds) {
              if (el) conflictRefs.current.set(cid, el);
              else conflictRefs.current.delete(cid);
            }
          }}
          className={`quote-mark quote-mark--${primary.status} ${isActive ? 'is-active' : ''}`}
          title={`${statusLabel}: ${primary.summary}`}
          onClick={() => {
            if (primary.isConflict && onSelectConflict) {
              onSelectConflict(primary.id, 'left');
            } else {
              onSelectItem(primary.id, 'left');
            }
          }}
        >
          {seg.text}
        </mark>
      );
    });
  }

  return (
    <section className="panel original-pane" aria-labelledby="original-pane-heading">
      <div className="panel-header">
        <div>
          <h2 id="original-pane-heading" className="panel-title">
            {isMultiMessage
              ? `Client Thread (${effectiveMessages.length} Messages)`
              : 'Client’s Original Message'}
          </h2>
          <p className="panel-subtitle">
            Shown word-for-word. Click any highlight to inspect its match or conflict pair.
          </p>
        </div>
        <div className="legend" aria-label="Highlight colors">
          <span className="legend-chip legend-confirmed">
            <span className="legend-swatch" aria-hidden="true" />
            Confirmed
          </span>
          <span className="legend-chip legend-unclear">
            <span className="legend-swatch" aria-hidden="true" />
            Unclear
          </span>
          {conflicts.length > 0 && (
            <span className="legend-chip legend-conflict">
              <span className="legend-swatch" aria-hidden="true" />
              Conflict
            </span>
          )}
        </div>
      </div>

      <div className="original-message-box" tabIndex={0} aria-label="Highlighted client message">
        {isMultiMessage ? (
          <div className="thread-timeline">
            {effectiveMessages.map((msg) => (
              <article
                key={msg.id}
                className={`thread-bubble ${
                  msg.source === 'client_reply' ? 'thread-bubble--reply' : ''
                }`}
              >
                <header className="thread-bubble-header">
                  <span
                    className={`thread-source-tag ${
                      msg.source === 'client_reply'
                        ? 'thread-source-tag--reply'
                        : 'thread-source-tag--initial'
                    }`}
                  >
                    {msg.source === 'client_reply' ? `Client Reply ${msg.index}` : `Msg ${msg.index}`}
                  </span>
                  <span className="thread-sender">{msg.sender}</span>
                  {msg.timestamp && <span className="thread-timestamp">{msg.timestamp}</span>}
                </header>
                <p className="original-message-text thread-bubble-text">
                  {renderHighlightedText(msg.text, msg.offset_start)}
                </p>
              </article>
            ))}
          </div>
        ) : (
          <p className="original-message-text">
            {renderHighlightedText(effectiveMessages[0].text, effectiveMessages[0].offset_start)}
          </p>
        )}
      </div>

      <div
        className={`original-summary-strip ${
          readiness.conflict_count > 0 ? 'original-summary-strip--four' : ''
        }`}
        aria-label="Jump to breakdown by status"
      >
        <button
          type="button"
          className="summary-stat summary-stat--confirmed"
          onClick={() => onFilterFromSummary('confirmed')}
        >
          <span className="summary-stat-num">{readiness.confirmed_count}</span>
          <span className="summary-stat-label">Confirmed</span>
        </button>
        <button
          type="button"
          className="summary-stat summary-stat--unclear"
          onClick={() => onFilterFromSummary('unclear')}
        >
          <span className="summary-stat-num">{readiness.unclear_count}</span>
          <span className="summary-stat-label">Unclear</span>
        </button>
        <button
          type="button"
          className="summary-stat summary-stat--missing"
          onClick={() => onFilterFromSummary('missing')}
        >
          <span className="summary-stat-num">{readiness.missing_count}</span>
          <span className="summary-stat-label">Missing</span>
        </button>
        {readiness.conflict_count > 0 && (
          <button
            type="button"
            className="summary-stat summary-stat--conflict"
            onClick={() => onFilterFromSummary('conflict')}
          >
            <span className="summary-stat-num">{readiness.conflict_count}</span>
            <span className="summary-stat-label">Conflicts</span>
          </button>
        )}
      </div>
    </section>
  );
}
