import { useState } from 'react';
import CopyButton from './CopyButton';

const TO_BE_CONFIRMED = 'To be confirmed';

export default function EditableBriefPane({
  briefFields,
  checklist,
  readiness,
  hasEdits,
  questionCount,
  onChangeBriefField,
  onToggleChecklistItem,
  onEditChecklistItem,
  onAddChecklistItem,
  onRemoveChecklistItem,
  onResetEdits,
  onPrevStep,
  onNextStep,
}) {
  const [newTask, setNewTask] = useState('');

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
      `Readiness: ${readiness.badge} (${readiness.confirmed_count} confirmed, ${readiness.unclear_count} unclear, ${readiness.missing_count} missing)`,
      '',
      'VERIFIED DETAILS:',
      ...briefFields.map((field) => `- ${field.label}: ${field.value || TO_BE_CONFIRMED}`),
      '',
      'DELIVERABLES CHECKLIST:',
      ...checklist.map((item) => `[${item.checked ? 'x' : ' '}] ${item.text}`),
    ];
    return lines.join('\n');
  }

  return (
    <div className="tab-card">
      <div className="tab-card-header">
        <div>
          <h3 className="tab-card-title">Draft Project Brief &amp; Checklist</h3>
          <p className="tab-card-subtitle">
            Filled strictly from Confirmed details. Click any field to edit or fill in a gap.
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
            className="btn-primary-outline btn-compact"
          />
        </div>
      </div>

      <div className="tab-scroll-area">
        <div className="brief-fields-grid">
          {briefFields.map((field) => {
            const isTbc = !field.value || field.value.trim() === TO_BE_CONFIRMED;
            const fieldId = `brief-field-${field.slot}`;
            return (
              <div key={field.slot} className="brief-field-group">
                <div className="brief-field-label-row">
                  <label htmlFor={fieldId} className="brief-field-label">
                    {field.label}
                  </label>
                  <span
                    className={`field-origin-tag ${
                      isTbc ? 'field-origin-tag--tbc' : 'field-origin-tag--verified'
                    }`}
                  >
                    {isTbc ? 'Needs answer' : 'Confirmed'}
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
                  type="text"
                  className="checklist-text-input"
                  value={item.text}
                  aria-label="Edit checklist item"
                  onChange={(e) => onEditChecklistItem(item.id, e.target.value)}
                />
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
        <button type="button" className="btn-primary btn-compact" onClick={onNextStep}>
          Next: Client Questions ({questionCount}) →
        </button>
      </div>
    </div>
  );
}
