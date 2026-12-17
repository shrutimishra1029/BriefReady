export default function ReplyClosurePanel({
  replyText,
  replyLoading,
  sampleReply,
  onChangeReplyText,
  onUseSampleReply,
  onSubmitReply,
  onClose,
}) {
  function handleSubmit(event) {
    event.preventDefault();
    if (!replyText.trim() || replyLoading) return;
    onSubmitReply();
  }

  return (
    <section className="reply-closure-panel" aria-labelledby="reply-closure-heading">
      <div className="reply-closure-top">
        <div>
          <h2 id="reply-closure-heading" className="reply-closure-title">
            Stage 2: Paste Client Reply to Close Gaps
          </h2>
          <p className="reply-closure-sub">
            Re-runs all 4 code rules + Conflict Detector on the client’s answer, tags resolved fields as{' '}
            <strong>Verified: Client Reply</strong>, preserves your manual edits, and shows a Before → After diff.
          </p>
        </div>
        <div className="reply-closure-top-actions">
          {sampleReply && (
            <button
              type="button"
              className="sample-chip"
              onClick={() => onUseSampleReply(sampleReply)}
            >
              Load sample client reply
            </button>
          )}
          <button type="button" className="btn-ghost btn-compact" onClick={onClose}>
            Close
          </button>
        </div>
      </div>

      <form onSubmit={handleSubmit}>
        <label htmlFor="client-reply-textarea" className="visually-hidden">
          Client follow-up reply
        </label>
        <textarea
          id="client-reply-textarea"
          rows={3}
          className="message-textarea reply-textarea"
          value={replyText}
          onChange={(e) => onChangeReplyText(e.target.value)}
          placeholder="Paste the client’s WhatsApp or email reply answering your questions (e.g. 'Launch date is 28 January, budget ₹30,000, UPI + card, I will send text and photos, 2 revisions')..."
        />
        <div className="reply-closure-actions">
          <span className="shortcut-hint">
            Vague replies stay flagged as Unclear · New contradictions trigger Conflict alerts
          </span>
          <button
            type="submit"
            className="btn-primary btn-compact"
            disabled={replyLoading || !replyText.trim()}
          >
            {replyLoading ? 'Re-Ingesting Reply…' : 'Re-Ingest & Diff Brief'}
          </button>
        </div>
      </form>
    </section>
  );
}
