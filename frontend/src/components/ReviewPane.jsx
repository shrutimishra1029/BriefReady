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
  readiness,
  activeItemId,
  scrollTrigger,
  selectionOrigin,
  filter,
  showTechnicalDetails,
  onChangeFilter,
  onSelectItem,
  onNextStep,
}) {
  const [viewMode, setViewMode] = useState('status'); // 'status' | 'slots'
  const itemRefs = useRef(new Map());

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
    if (!activeItemId || selectionOrigin !== 'left') return;
    const node = itemRefs.current.get(activeItemId);
    if (node) {
      node.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  }, [activeItemId, scrollTrigger, selectionOrigin]);

  function renderAuditItem(item, showSlotChip = false) {
    const meta = STATUS_META[item.status];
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
              {showSlotChip && (
                <span className="slot-origin-chip">{slotTitleById[item.slot]}</span>
              )}
              {item.parsed_value && <span className="meta-chip">{item.parsed_value}</span>}
              <span className="jump-hint">Show in message</span>
            </div>
            <p className="audit-item-summary">{item.summary}</p>
            <div className="audit-quote-row">
              <span className="audit-quote-pill">“{item.quote}”</span>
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
    filter === 'all' ? ['confirmed', 'unclear', 'missing'] : [filter];

  return (
    <div className="tab-card">
      <div className="tab-card-toolbar">
        <div className="filter-pills" role="group" aria-label="Filter items by status">
          {[
            {
              id: 'all',
              label: `All (${
                readiness.confirmed_count + readiness.unclear_count + readiness.missing_count
              })`,
            },
            { id: 'confirmed', label: `Confirmed (${readiness.confirmed_count})` },
            { id: 'unclear', label: `Unclear (${readiness.unclear_count})` },
            { id: 'missing', label: `Missing (${readiness.missing_count})` },
          ].map((tab) => (
            <button
              key={tab.id}
              type="button"
              className={`filter-pill ${filter === tab.id ? 'is-selected' : ''}`}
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
          : slots.map((slot) => {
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
          Step 1 of 3 · Everything above is verified against the client’s exact words.
        </span>
        <button type="button" className="btn-primary btn-compact" onClick={onNextStep}>
          Next: Edit Draft Brief →
        </button>
      </div>
    </div>
  );
}
