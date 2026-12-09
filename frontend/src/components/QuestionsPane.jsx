import CopyButton from './CopyButton';

export default function QuestionsPane({
  questions,
  selectedQuestionIds,
  onToggleQuestion,
  onEditQuestion,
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

    const lines = [
      'Thanks for sharing the details! Before I finalize the quote and timeline, could you clarify a few quick points?',
      '',
    ];

    let num = 1;
    if (activeBlockers.length > 0) {
      lines.push('To finalize scope & quote:');
      for (const q of activeBlockers) {
        lines.push(`${num}. ${q.question}`);
        num += 1;
      }
      lines.push('');
    }
    if (activeKickoff.length > 0) {
      lines.push('For smooth kickoff:');
      for (const q of activeKickoff) {
        lines.push(`${num}. ${q.question}`);
        num += 1;
      }
    }
    return lines.join('\n').trim();
  }

  return (
    <div className="tab-card">
      <div className="tab-card-header">
        <div>
          <h3 className="tab-card-title">Ready-to-Send Client Questions</h3>
          <p className="tab-card-subtitle">
            Short, prioritised list (max 6) so clients reply quickly. Uncheck or edit any line before copying.
          </p>
        </div>
        {questions.length > 0 && (
          <CopyButton
            getText={formatQuestionsForCopy}
            label={`Copy ${selectedCount} Question${selectedCount !== 1 ? 's' : ''}`}
            className="btn-primary-solid btn-compact"
          />
        )}
      </div>

      <div className="tab-scroll-area">
        {questions.length === 0 ? (
          <div className="empty-questions-card">
            <div className="empty-questions-icon" aria-hidden="true">✓</div>
            <h4>No follow-up questions needed</h4>
            <p>
              Every core decision has concrete, verified evidence in the client’s message.
              You can copy the brief and kick off right away.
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
                    <li key={q.id} className="question-card question-card--blocker">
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
        {questions.length > 0 && (
          <CopyButton
            getText={formatQuestionsForCopy}
            label="Copy for WhatsApp / Email"
            className="btn-primary-solid btn-compact"
          />
        )}
      </div>
    </div>
  );
}
