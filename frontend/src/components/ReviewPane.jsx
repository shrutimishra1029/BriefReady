import { useEffect, useMemo, useRef, useState } from 'react';

const STATUS_META = {
  confirmed: {
    label: 'Confirmed',
    heading: 'Confirmed Requirements',
    helper: 'Clearly stated in the message with concrete details.',
    icon: '✓',
  },
  unclear: {
    label: 'Unclear',
    heading: 'Unclear Wording',
    helper: 'Mentioned, but subjective or vague — needs client clarification.',
    icon: '!',
  },
  missing: {
    label: 'Missing',
    heading: 'Decisions Still Missing',
    helper: 'Not mentioned at all, but needed before quoting or starting.',
    icon: '○',
  },
};

export default function ReviewPane({
  slots,
  conflicts = [],
  readiness,
  activeItemId,
  activeConflictId,
  scrollTrigger,
  selectionOrigin,
  filter,
  showTechnicalDetails,
  onChangeFilter,
  onSelectItem,
  onSelectConflict,
  onNextStep,
}) {
  const [viewMode, setViewMode] = useState('status'); // 'status' | 'slots'
  const itemRefs = useRef(new Map());
  const conflictRefs = useRef(new Map());

  const slotTitleById = useMemo(() => {
    const map = {};
    for (const s of slots) {
      map[s.slot] = s.title;
    }
    return map;
  }, [slots]);

  const groupedByStatus = useMemo(() => {
    const groups = { confirmed: [], unclear: [], missing: [] };
    for (const s of slots) {
      for (const item of s.items) {
        groups[item.status]?.push({ ...item, slotTitle: s.title });
      }
    }
    return groups;
  }, [slots]);

  useEffect(() => {
    if (selectionOrigin !== 'left') return;
    if (activeConflictId) {
      const cNode = conflictRefs.current.get(activeConflictId);
      if (cNode) cNode.scrollIntoView({ behavior: 'smooth', block: 'center' });
      return;
    }
    if (!activeItemId) return;
    const node = itemRefs.current.get(activeItemId);
    if (node) {
      node.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  }, [activeItemId, activeConflictId, scrollTrigger, selectionOrigin]);

  function renderConflictCard(conflict) {
    const isActive = activeConflictId === conflict.id;
    return (
      <li
        key={conflict.id}
        ref={(el) => {
          if (el) conflictRefs.current.set(conflict.id, el);
          else conflictRefs.current.delete(conflict.id);
        }}
        className={`audit-item audit-item--conflict ${isActive ? 'is-active' : ''}`}
      >
        <button
          type="button"
          className="audit-item-trigger"
          onClick={() => onSelectConflict && onSelectConflict(conflict.id, 'right')}
        >
          <div className="audit-item-top">
            <span className="status-badge status-badge--conflict">
              <span aria-hidden="true">⚡</span>
              Conflict
            </span>
            <span className="slot-origin-chip">{slotTitleById[conflict.slot]}</span>
            <span className="jump-hint">Highlight both quotes</span>
          </div>
          <p className="audit-item-summary">{conflict.title}</p>
          <p className="conflict-explanation">{conflict.explanation}</p>
          <div className="conflict-quotes-pair">
            <div className="conflict-quote-box">
              <span className="conflict-quote-origin">
                {conflict.message_label_a || 'Quote A'}
              </span>
              <span className="audit-quote-pill">“{conflict.quote_a}”</span>
            </div>
            <span className="conflict-vs" aria-hidden="true">vs</span>
            <div className="conflict-quote-box">
              <span className="conflict-quote-origin">
                {conflict.message_label_b || 'Quote B'}
              </span>
              <span className="audit-quote-pill">“{conflict.quote_b}”</span>
            </div>
          </div>
        </button>
      </li>
    );
  }

  function renderAuditItem(item, showSlotChip = false) {
    const meta = STATUS_META[item.status];
    if (!meta) return null;
    const isQuoted = item.quote !== null && item.start !== null;
    const isActive = activeItemId === item.id;

    return (
      <li
        key={item.id}
        ref={(el) => {
          if (el) itemRefs.current.set(item.id, el);
          else itemRefs.current.delete(item.id);
        }}
        className={`audit-item audit-item--${item.status} ${isActive ? 'is-active' : ''}`}
      >
        {isQuoted ? (
          <button
            type="button"
            className="audit-item-trigger"
            onClick={() => onSelectItem(item.id, 'right')}
          >
            <div className="audit-item-top">
              <span className={`status-badge status-badge--${item.status}`}>
                <span aria-hidden="true">{meta.icon}</span>
                {meta.label}
              </span>
              {item.source === 'client_reply' && (
                <span className="provenance-chip provenance-chip--reply">From Reply</span>
              )}
              {showSlotChip && (
                <span className="slot-origin-chip">{slotTitleById[item.slot]}</span>
              )}
              {item.parsed_value && <span className="meta-chip">{item.parsed_value}</span>}
              <span className="jump-hint">Show in message</span>
            </div>
            <p className="audit-item-summary">{item.summary}</p>
            <div className="audit-quote-row">
              <span className="audit-quote-pill">“{item.quote}”</span>
              {item.message_label && (
                <span className="audit-offsets">{item.message_label}</span>
              )}
              {showTechnicalDetails && (
                <span className="audit-offsets">
                  {item.match_type === 'fuzzy' ? 'fuzzy · ' : 'exact · '}
                  chars {item.start}–{item.end}
                </span>
              )}
            </div>
            {showTechnicalDetails && item.rule_notes?.length > 0 && (
              <p className="audit-tech-note">{item.rule_notes.join(' ')}</p>
            )}
          </button>
        ) : (
          <div className="audit-item-static">
            <div className="audit-item-top">
              <span className="status-badge status-badge--missing">
                <span aria-hidden="true">{meta.icon}</span>
                {meta.label}
              </span>
              {showSlotChip && (
                <span className="slot-origin-chip">{slotTitleById[item.slot]}</span>
              )}
              {item.is_blocker && <span className="blocker-tag">Quote blocker</span>}
            </div>
            <p className="audit-item-summary">{item.summary}</p>
          </div>
        )}
      </li>
    );
  }

  const statusesToRender =
    filter === 'all'
      ? ['confirmed', 'unclear', 'missing']
      : filter === 'conflict'
        ? []
        : [filter];

  const showConflictsSection =
    conflicts.length > 0 && (filter === 'all' || filter === 'conflict');

  const filterTabs = [
    {
      id: 'all',
      label: `All (${
        readiness.confirmed_count +
        readiness.unclear_count +
        readiness.missing_count +
        (readiness.conflict_count || 0)
      })`,
    },
    ...(conflicts.length > 0
      ? [{ id: 'conflict', label: `Conflicts (${conflicts.length})` }]
      : []),
    { id: 'confirmed', label: `Confirmed (${readiness.confirmed_count})` },
    { id: 'unclear', label: `Unclear (${readiness.unclear_count})` },
    { id: 'missing', label: `Missing (${readiness.missing_count})` },
  ];

  return (
    <div className="tab-card">
      <div className="tab-card-toolbar">
        <div className="filter-pills" role="group" aria-label="Filter items by status">
          {filterTabs.map((tab) => (
            <button
              key={tab.id}
              type="button"
              className={`filter-pill ${
                tab.id === 'conflict' ? 'filter-pill--conflict' : ''
              } ${filter === tab.id ? 'is-selected' : ''}`}
              aria-pressed={filter === tab.id}
              onClick={() => onChangeFilter(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <div className="view-switcher" role="group" aria-label="Organize breakdown">
          <button
            type="button"
            className={`view-switch-btn ${viewMode === 'status' ? 'is-selected' : ''}`}
            aria-pressed={viewMode === 'status'}
            onClick={() => setViewMode('status')}
          >
            By Status
          </button>
          <button
            type="button"
            className={`view-switch-btn ${viewMode === 'slots' ? 'is-selected' : ''}`}
            aria-pressed={viewMode === 'slots'}
            onClick={() => setViewMode('slots')}
          >
            7 Slots
          </button>
        </div>
      </div>

      <div className="tab-scroll-area">
        {showConflictsSection && (
          <section className="group-section">
            <header className="group-section-header">
              <div>
                <h3 className="group-section-title group-section-title--conflict">
                  Contradictions &amp; Scope Conflicts
                </h3>
                <p className="group-section-helper">
                  Conflicting claims found across the client’s messages — click to highlight both quotes.
                </p>
              </div>
              <span className="mini-count mini-count--conflict">{conflicts.length}</span>
            </header>
            <ul className="slot-items">{conflicts.map((c) => renderConflictCard(c))}</ul>
          </section>
        )}

        {viewMode === 'status'
          ? statusesToRender.map((statusKey) => {
              const items = groupedByStatus[statusKey];
              const meta = STATUS_META[statusKey];
              return (
                <section key={statusKey} className="group-section">
                  <header className="group-section-header">
                    <div>
                      <h3 className="group-section-title">{meta.heading}</h3>
                      <p className="group-section-helper">{meta.helper}</p>
                    </div>
                    <span className={`mini-count mini-count--${statusKey}`}>
                      {items.length}
                    </span>
                  </header>

                  {items.length === 0 ? (
                    <p className="empty-group-note">
                      {statusKey === 'confirmed'
                        ? 'No concrete requirements confirmed yet.'
                        : statusKey === 'unclear'
                          ? 'No vague wording found.'
                          : 'No missing decisions — all 7 slots are covered.'}
                    </p>
                  ) : (
                    <ul className="slot-items">
                      {items.map((item) => renderAuditItem(item, true))}
                    </ul>
                  )}
                </section>
              );
            })
          : filter !== 'conflict' &&
            slots.map((slot) => {
              const visibleItems =
                filter === 'all'
                  ? slot.items
                  : slot.items.filter((item) => item.status === filter);

              if (filter !== 'all' && visibleItems.length === 0) {
                return null;
              }

              return (
                <section key={slot.slot} className="group-section">
                  <header className="group-section-header">
                    <div className="slot-title-group">
                      <span className="slot-number" aria-hidden="true">
                        {slot.order}
                      </span>
                      <div>
                        <h3 className="group-section-title">{slot.title}</h3>
                        <p className="group-section-helper">{slot.hint}</p>
                      </div>
                    </div>
                  </header>

                  <ul className="slot-items">
                    {visibleItems.map((item) => renderAuditItem(item, false))}
                  </ul>
                </section>
              );
            })}
      </div>

      <div className="step-footer">
        <span className="step-footer-hint">
          Step 1 of 3 · Verified against exact client quotes &amp; cross-message conflict rules.
        </span>
        <button type="button" className="btn-primary btn-compact" onClick={onNextStep}>
          Next: Edit Draft Brief →
        </button>
      </div>
    </div>
  );
}
