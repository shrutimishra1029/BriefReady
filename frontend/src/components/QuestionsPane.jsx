import CopyButton from './CopyButton';

export default function QuestionsPane({
  questions,
  selectedQuestionIds,
  tone,
  onChangeTone,
  onToggleQuestion,
  onEditQuestion,
  onOpenReplyPanel,
  onPrevStep,
}) {
  const blockers = questions.filter((q) => q.priority === 'blocker');
  const kickoff = questions.filter((q) => q.priority === 'kickoff');
  const selectedCount = questions.filter((q) => selectedQuestionIds.has(q.id)).length;

  function formatQuestionsForCopy() {
    const active = questions.filter((q) => selectedQuestionIds.has(q.id));
    if (active.length === 0) return '';

    const activeBlockers = active.filter((q) => q.priority === 'blocker');
    const activeKickoff = active.filter((q) => q.priority === 'kickoff');

    const lines =
      tone === 'formal'
        ? [
            'Subject: Quick Clarifications Before Finalizing Your Project Quote & Timeline',
            '',
            'Hello,',
            '',
            'Thank you for sharing your project details. Before I finalize the formal quote and delivery schedule, could you please clarify the following points?',
            '',
          ]
        : [
            'Hey! Thanks for sharing the details — quick few points to clarify before I send over the quote & timeline:',
            '',
          ];

    let num = 1;
    if (activeBlockers.length > 0) {
      lines.push(tone === 'formal' ? 'Key Items to Finalize Scope & Quote:' : 'To lock in scope & quote:');
      for (const q of activeBlockers) {
        lines.push(`${num}. ${q.question}`);
        num += 1;
      }
      lines.push('');
    }
    if (activeKickoff.length > 0) {
      lines.push(tone === 'formal' ? 'Additional Details for Kickoff:' : 'For smooth kickoff:');
      for (const q of activeKickoff) {
        lines.push(`${num}. ${q.question}`);
        num += 1;
      }
    }

    if (tone === 'formal') {
      lines.push('', 'Once confirmed, I will share the updated project brief and final quotation.', '', 'Best regards,');
    } else {
      lines.push('', 'Once you reply with these, I’ll update the brief and share the exact quote!');
    }
    return lines.join('\n').trim();
  }

  return (
    <div className="tab-card">
      <div className="tab-card-header">
        <div>
          <h3 className="tab-card-title">Ready-to-Send Client Questions</h3>
          <p className="tab-card-subtitle">
            Prioritised (conflicts &amp; blockers first, max 6). Switch tone or edit any line before copying.
          </p>
        </div>

        <div className="questions-header-controls">
          <div className="view-switcher" role="group" aria-label="Message tone">
            <button
              type="button"
              className={`view-switch-btn ${tone === 'casual' ? 'is-selected' : ''}`}
              aria-pressed={tone === 'casual'}
              onClick={() => onChangeTone('casual')}
            >
              WhatsApp (Casual)
            </button>
            <button
              type="button"
              className={`view-switch-btn ${tone === 'formal' ? 'is-selected' : ''}`}
              aria-pressed={tone === 'formal'}
              onClick={() => onChangeTone('formal')}
            >
              Email (Formal)
            </button>
          </div>

          {questions.length > 0 && (
            <CopyButton
              getText={formatQuestionsForCopy}
              label={`Copy ${selectedCount} Question${selectedCount !== 1 ? 's' : ''}`}
              className="btn-primary-solid btn-compact"
            />
          )}
        </div>
      </div>

      <div className="tab-scroll-area">
        {questions.length === 0 ? (
          <div className="empty-questions-card">
            <div className="empty-questions-icon" aria-hidden="true">✓</div>
            <h4>No follow-up questions needed</h4>
            <p>
              Every core decision has concrete, verified evidence in the client’s message.
              You can export the Sign-Off PDF or copy the brief and kick off right away.
            </p>
          </div>
        ) : (
          <div className="question-groups">
            {blockers.length > 0 && (
              <div className="question-group">
                <h4 className="question-group-heading question-group-heading--blocker">
                  Ask Before Quoting ({blockers.length})
                </h4>
                <ul className="question-list">
                  {blockers.map((q) => (
                    <li
                      key={q.id}
                      className={`question-card ${
                        q.is_conflict ? 'question-card--conflict' : 'question-card--blocker'
                      }`}
                    >
                      <div className="question-card-row">
                        <input
                          type="checkbox"
                          id={`include-${q.id}`}
                          checked={selectedQuestionIds.has(q.id)}
                          onChange={() => onToggleQuestion(q.id)}
                          aria-label={`Include question: ${q.question}`}
                        />
                        <div className="question-card-body">
                          {q.is_conflict && (
                            <span className="status-badge status-badge--conflict question-conflict-pill">
                              ⚡ Conflict Reconciliation
                            </span>
                          )}
                          <textarea
                            id={`q-text-${q.id}`}
                            name={`q-text-${q.id}`}
                            rows={3}
                            className="question-textarea"
                            value={q.question}
                            aria-label="Edit blocker question"
                            onChange={(e) => onEditQuestion(q.id, e.target.value)}
                          />
                          <p className="question-reason">Why: {q.reason}</p>
                        </div>
                      </div>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {kickoff.length > 0 && (
              <div className="question-group">
                <h4 className="question-group-heading question-group-heading--kickoff">
                  Clarify for Kickoff ({kickoff.length})
                </h4>
                <ul className="question-list">
                  {kickoff.map((q) => (
                    <li key={q.id} className="question-card question-card--kickoff">
                      <div className="question-card-row">
                        <input
                          type="checkbox"
                          id={`include-${q.id}`}
                          checked={selectedQuestionIds.has(q.id)}
                          onChange={() => onToggleQuestion(q.id)}
                          aria-label={`Include question: ${q.question}`}
                        />
                        <div className="question-card-body">
                          <textarea
                            id={`q-text-${q.id}`}
                            name={`q-text-${q.id}`}
                            rows={3}
                            className="question-textarea"
                            value={q.question}
                            aria-label="Edit kickoff question"
                            onChange={(e) => onEditQuestion(q.id, e.target.value)}
                          />
                          <p className="question-reason">Why: {q.reason}</p>
                        </div>
                      </div>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </div>

      <div className="step-footer">
        <button type="button" className="btn-ghost btn-compact" onClick={onPrevStep}>
          ← Back to Draft Brief
        </button>
        <div className="step-footer-actions">
          <button
            type="button"
            className="btn-primary-outline btn-compact"
            onClick={onOpenReplyPanel}
          >
            Got Reply? Re-Ingest →
          </button>
          {questions.length > 0 && (
            <CopyButton
              getText={formatQuestionsForCopy}
              label={tone === 'formal' ? 'Copy Email' : 'Copy for WhatsApp'}
              className="btn-primary-solid btn-compact"
            />
          )}
        </div>
      </div>
    </div>
  );
}
