import { useEffect, useMemo, useRef } from 'react';

/**
 * Splits `originalText` into exact, lossless segments so overlapping or adjacent
 * highlights never duplicate or alter a single character of the client's message.
 */
function buildHighlightSegments(text, items) {
  const quoted = items.filter(
    (item) =>
      (item.status === 'confirmed' || item.status === 'unclear') &&
      typeof item.start === 'number' &&
      typeof item.end === 'number' &&
      item.start >= 0 &&
      item.end <= text.length &&
      item.start < item.end
  );

  if (quoted.length === 0) {
    return [{ start: 0, end: text.length, text, items: [] }];
  }

  const boundarySet = new Set([0, text.length]);
  for (const item of quoted) {
    boundarySet.add(item.start);
    boundarySet.add(item.end);
  }
  const boundaries = Array.from(boundarySet).sort((a, b) => a - b);

  const segments = [];
  for (let i = 0; i < boundaries.length - 1; i += 1) {
    const start = boundaries[i];
    const end = boundaries[i + 1];
    if (start === end) continue;
    const covering = quoted.filter((item) => item.start <= start && item.end >= end);
    segments.push({
      start,
      end,
      text: text.slice(start, end),
      items: covering,
    });
  }
  return segments;
}

export default function OriginalMessagePane({
  originalText,
  items,
  readiness,
  activeItemId,
  scrollTrigger,
  onSelectItem,
  onFilterFromSummary,
}) {
  const markRefs = useRef(new Map());

  const segments = useMemo(
    () => buildHighlightSegments(originalText, items),
    [originalText, items]
  );

  useEffect(() => {
    if (!activeItemId) return;
    const node = markRefs.current.get(activeItemId);
    if (node) {
      node.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  }, [activeItemId, scrollTrigger]);

  const assignedAnchorIds = new Set();

  return (
    <section className="panel original-pane" aria-labelledby="original-pane-heading">
      <div className="panel-header">
        <div>
          <h2 id="original-pane-heading" className="panel-title">
            Client’s Original Message
          </h2>
          <p className="panel-subtitle">
            Shown word-for-word. Click any highlight to inspect its match.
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
        </div>
      </div>

      <div className="original-message-box" tabIndex={0} aria-label="Highlighted client message">
        <p className="original-message-text">
          {segments.map((seg, index) => {
            if (seg.items.length === 0) {
              return <span key={index}>{seg.text}</span>;
            }

            const activeInside = seg.items.find((i) => i.id === activeItemId);
            const primary =
              activeInside ||
              seg.items.find((i) => i.status === 'unclear') ||
              seg.items[0];
            const isActive = Boolean(activeInside);

            const anchorIds = seg.items
              .map((i) => i.id)
              .filter((id) => {
                if (assignedAnchorIds.has(id)) return false;
                assignedAnchorIds.add(id);
                return true;
              });

            return (
              <mark
                key={index}
                ref={(el) => {
                  for (const id of anchorIds) {
                    if (el) markRefs.current.set(id, el);
                    else markRefs.current.delete(id);
                  }
                }}
                className={`quote-mark quote-mark--${primary.status} ${
                  isActive ? 'is-active' : ''
                }`}
                title={`${primary.status === 'confirmed' ? 'Confirmed' : 'Unclear'}: ${primary.summary}`}
                onClick={() => onSelectItem(primary.id, 'left')}
              >
                {seg.text}
              </mark>
            );
          })}
        </p>
      </div>

      <div className="original-summary-strip" aria-label="Jump to breakdown by status">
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
      </div>
    </section>
  );
}
