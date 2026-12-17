import { useState } from 'react';
import CopyButton from './CopyButton';

const TO_BE_CONFIRMED = 'To be confirmed';

const PROVENANCE_META = {
  initial_message: {
    label: 'Verified: Initial Message',
    cls: 'field-origin-tag--verified',
  },
  client_reply: {
    label: 'Verified: Client Reply',
    cls: 'field-origin-tag--reply',
  },
  user_edited: {
    label: 'User-Edited',
    cls: 'field-origin-tag--edited',
  },
  missing: {
    label: 'Needs Answer',
    cls: 'field-origin-tag--tbc',
  },
};

export default function EditableBriefPane({
  briefFields,
  checklist,
  readiness,
  replyDiff,
  hasEdits,
  questionCount,
  exportingPdf,
  onChangeBriefField,
  onToggleChecklistItem,
  onEditChecklistItem,
  onAddChecklistItem,
  onRemoveChecklistItem,
  onResetEdits,
  onDownloadMarkdown,
  onExportPdf,
  onOpenReplyPanel,
  onPrevStep,
  onNextStep,
}) {
  const [newTask, setNewTask] = useState('');
  const [showDiffDetails, setShowDiffDetails] = useState(true);

  function handleAddSubmit(event) {
    event.preventDefault();
    const trimmed = newTask.trim();
    if (!trimmed) return;
    onAddChecklistItem(trimmed);
    setNewTask('');
  }

  function handleFieldFocus(event, value) {
    if (value.trim() === TO_BE_CONFIRMED) {
      event.target.select();
    }
  }

  function formatBriefForCopy() {
    const lines = [
      'PROJECT BRIEF (Verified by BriefReady)',
      `Readiness: ${readiness.badge} (${readiness.confirmed_count} confirmed, ${readiness.unclear_count} unclear, ${readiness.missing_count} missing${readiness.conflict_count ? `, ${readiness.conflict_count} conflicts` : ''})`,
      '',
      'VERIFIED DETAILS (with Provenance):',
      ...briefFields.map((field) => {
        const prov = PROVENANCE_META[field.provenance]?.label || 'Needs Answer';
        return `- ${field.label}: ${field.value || TO_BE_CONFIRMED} [${prov}]`;
      }),
      '',
      'DELIVERABLES CHECKLIST:',
      ...checklist.map((item) => `[${item.checked ? 'x' : ' '}] ${item.text}`),
    ];
    return lines.join('\n');
  }

  const changedDiffRows = replyDiff?.field_diffs?.filter((d) => d.change_type !== 'unchanged') || [];

  return (
    <div className="tab-card">
      <div className="tab-card-header">
        <div>
          <h3 className="tab-card-title">Draft Project Brief &amp; Checklist</h3>
          <p className="tab-card-subtitle">
            Every field tracks its exact source (Initial Message, Client Reply, or User-Edited).
          </p>
        </div>
        <div className="brief-header-actions">
          {hasEdits && (
            <button type="button" className="btn-ghost btn-compact" onClick={onResetEdits}>
              Reset
            </button>
          )}
          <CopyButton
            getText={formatBriefForCopy}
            label="Copy Brief"
            className="btn-secondary btn-compact"
          />
          <button
            type="button"
            className="btn-secondary btn-compact"
            onClick={onDownloadMarkdown}
          >
            Export .md
          </button>
          <button
            type="button"
            className="btn-primary-outline btn-compact"
            onClick={onExportPdf}
            disabled={exportingPdf}
          >
            {exportingPdf ? 'Building PDF…' : 'Sign-Off PDF'}
          </button>
        </div>
      </div>

      <div className="tab-scroll-area">
        {/* Visual Before -> After Brief Diff Banner (shown after Stage-2 Client Reply Re-Ingestion) */}
        {replyDiff && (
          <section className="reply-diff-card" aria-label="Before and after client reply diff">
            <div className="reply-diff-header">
              <div>
                <h4 className="reply-diff-title">Before → After Reply Diff</h4>
                <p className="reply-diff-transition">
                  Readiness: <strong>{replyDiff.before_badge}</strong> →{' '}
                  <strong className="reply-diff-after">{replyDiff.after_badge}</strong>
                  {' · '}
                  <span className="diff-delta diff-delta--pos">
                    {replyDiff.confirmed_delta >= 0 ? `+${replyDiff.confirmed_delta}` : replyDiff.confirmed_delta} confirmed
                  </span>
                  {replyDiff.missing_delta !== 0 && (
                    <span className="diff-delta">
                      {' · '}
                      {replyDiff.missing_delta > 0 ? `+${replyDiff.missing_delta}` : replyDiff.missing_delta} missing
                    </span>
                  )}
                </p>
              </div>
              <button
                type="button"
                className="inline-link-btn"
                onClick={() => setShowDiffDetails((v) => !v)}
              >
                {showDiffDetails ? 'Hide diff' : 'Show diff'}
              </button>
            </div>

            {replyDiff.closed_blockers.length > 0 && (
              <p className="reply-diff-closed">
                <strong>Closed blockers:</strong> {replyDiff.closed_blockers.join(', ')}
              </p>
            )}

            {showDiffDetails && changedDiffRows.length > 0 && (
              <ul className="reply-diff-list">
                {changedDiffRows.map((d) => (
                  <li key={d.slot} className={`reply-diff-row reply-diff-row--${d.change_type}`}>
                    <div className="reply-diff-row-top">
                      <strong>{d.label}</strong>
                      <span className={`diff-tag diff-tag--${d.change_type}`}>
                        {d.change_type === 'resolved'
                          ? 'Resolved by Reply'
                          : d.change_type === 'updated'
                            ? 'Updated by Reply'
                            : d.change_type === 'preserved_user_edit'
                              ? 'User Edit Preserved'
                              : 'New Conflict'}
                      </span>
                    </div>
                    <div className="reply-diff-values">
                      <span className="diff-before">− {d.before_value}</span>
                      <span className="diff-after">+ {d.after_value}</span>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>
        )}

        <div className="brief-fields-grid">
          {briefFields.map((field) => {
            const isTbc = !field.value || field.value.trim() === TO_BE_CONFIRMED;
            const provKey = isTbc ? 'missing' : field.provenance || (field.is_confirmed ? 'initial_message' : 'missing');
            const provMeta = PROVENANCE_META[provKey] || PROVENANCE_META.missing;
            const fieldId = `brief-field-${field.slot}`;
            return (
              <div key={field.slot} className="brief-field-group">
                <div className="brief-field-label-row">
                  <label htmlFor={fieldId} className="brief-field-label">
                    {field.label}
                  </label>
                  <span className={`field-origin-tag ${provMeta.cls}`}>
                    {provMeta.label}
                  </span>
                </div>
                <textarea
                  id={fieldId}
                  name={field.slot}
                  rows={field.value.length > 72 ? 2 : 1}
                  className={`brief-input ${isTbc ? 'is-tbc' : ''}`}
                  value={field.value}
                  onFocus={(e) => handleFieldFocus(e, field.value)}
                  onChange={(e) => onChangeBriefField(field.slot, e.target.value)}
                  placeholder={TO_BE_CONFIRMED}
                />
                {field.source_quotes && field.source_quotes.length > 0 && provKey !== 'user_edited' && (
                  <p className="brief-evidence-line">
                    Evidence: {field.source_quotes.slice(0, 2).map((q) => `“${q}”`).join(' · ')}
                  </p>
                )}
              </div>
            );
          })}
        </div>

        <div className="checklist-section">
          <div className="checklist-header">
            <h4 className="subsection-title">Deliverables Checklist</h4>
            <span className="subsection-meta">
              {checklist.filter((c) => c.checked).length} of {checklist.length} done
            </span>
          </div>

          <ul className="checklist-list">
            {checklist.map((item) => (
              <li
                key={item.id}
                className={`checklist-row ${item.checked ? 'is-checked' : ''} ${
                  item.is_placeholder ? 'is-placeholder' : ''
                }`}
              >
                <input
                  type="checkbox"
                  id={`chk-${item.id}`}
                  checked={item.checked}
                  onChange={() => onToggleChecklistItem(item.id)}
                  aria-label={`Mark "${item.text}" complete`}
                />
                <input
                  id={`chk-text-${item.id}`}
                  name={`chk-text-${item.id}`}
                  type="text"
                  className="checklist-text-input"
                  value={item.text}
                  aria-label="Edit checklist item"
                  onChange={(e) => onEditChecklistItem(item.id, e.target.value)}
                />
                {item.provenance === 'client_reply' && (
                  <span className="chk-prov-tag chk-prov-tag--reply">Reply</span>
                )}
                {item.provenance === 'user_edited' && (
                  <span className="chk-prov-tag chk-prov-tag--edited">Edited</span>
                )}
                <button
                  type="button"
                  className="icon-remove-btn"
                  aria-label={`Remove "${item.text}"`}
                  onClick={() => onRemoveChecklistItem(item.id)}
                >
                  ×
                </button>
              </li>
            ))}
          </ul>

          <form className="add-checklist-form" onSubmit={handleAddSubmit}>
            <label htmlFor="new-checklist-item" className="visually-hidden">
              Add deliverable item
            </label>
            <input
              id="new-checklist-item"
              type="text"
              className="add-checklist-input"
              value={newTask}
              onChange={(e) => setNewTask(e.target.value)}
              placeholder="Add another deliverable..."
            />
            <button type="submit" className="btn-secondary btn-compact">
              Add
            </button>
          </form>
        </div>
      </div>

      <div className="step-footer">
        <button type="button" className="btn-ghost btn-compact" onClick={onPrevStep}>
          ← Back to Audit
        </button>
        <div className="step-footer-actions">
          <button
            type="button"
            className="btn-secondary btn-compact"
            onClick={onOpenReplyPanel}
          >
            Paste Client Reply
          </button>
          <button type="button" className="btn-primary btn-compact" onClick={onNextStep}>
            Next: Client Questions ({questionCount}) →
          </button>
        </div>
      </div>
    </div>
  );
}
