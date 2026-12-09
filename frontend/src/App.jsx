import { useEffect, useRef, useState } from 'react';
import { fetchHealth, fetchSamples, reviewClientMessage } from './api';
import CopyButton from './components/CopyButton';
import EditableBriefPane from './components/EditableBriefPane';
import OriginalMessagePane from './components/OriginalMessagePane';
import QuestionsPane from './components/QuestionsPane';
import ReviewPane from './components/ReviewPane';

const SHORT_LABELS = {
  'cake-shop': 'Cake shop site',
  'hinglish-whatsapp': 'Hinglish WhatsApp',
  'ultra-short': '3-word request',
  'promo-video': 'Promo video',
  'detailed-ready': 'Detailed brief',
  'logo-vague': 'Vague branding',
};

const FALLBACK_SAMPLES = [
  {
    id: 'cake-shop',
    title: 'Cake shop site',
    tag: 'Website',
    message:
      'Hi, I need a modern 5-page website for my cake shop with online ordering. I will send my logo. Want it done quickly.',
  },
  {
    id: 'hinglish-whatsapp',
    title: 'Hinglish WhatsApp',
    tag: 'Hinglish',
    message:
      'Bhai ek simple sa portfolio website chahiye for my photography studio, 3 pages enough hai with contact form and WhatsApp button. Budget sasta rakhna, aur thoda jaldi chahiye, baaki details baad mein dekh lenge.',
  },
  {
    id: 'ultra-short',
    title: '3-word request',
    tag: 'Edge case',
    message: 'Need a website.',
  },
];

const WORKSPACE_TABS = ['audit', 'brief', 'questions'];

export default function App() {
  const [health, setHealth] = useState(null);
  const [samples, setSamples] = useState(FALLBACK_SAMPLES);
  const [message, setMessage] = useState(FALLBACK_SAMPLES[0].message);
  const [forceOffline, setForceOffline] = useState(false);

  const [loading, setLoading] = useState(false);
  const [slowWakeNotice, setSlowWakeNotice] = useState(false);
  const [error, setError] = useState('');
  const [review, setReview] = useState(null);

  // Guided right-pane tab state
  const [activeTab, setActiveTab] = useState('audit'); // 'audit' | 'brief' | 'questions'
  const [auditFilter, setAuditFilter] = useState('all');

  // Editable outputs
  const [briefFields, setBriefFields] = useState([]);
  const [checklist, setChecklist] = useState([]);
  const [questions, setQuestions] = useState([]);
  const [selectedQuestionIds, setSelectedQuestionIds] = useState(new Set());
  const [hasBriefEdits, setHasBriefEdits] = useState(false);

  // Split-screen quote focus state
  const [activeItemId, setActiveItemId] = useState(null);
  const [selectionOrigin, setSelectionOrigin] = useState(null);
  const [scrollTrigger, setScrollTrigger] = useState(0);

  // Optional developer/judge inspection drawer
  const [showAuditDetails, setShowAuditDetails] = useState(false);
  const [showOfflineInfo, setShowOfflineInfo] = useState(false);

  const didInitialReview = useRef(false);
  const tabRefs = useRef({});

  useEffect(() => {
    fetchHealth()
      .then((data) => setHealth(data))
      .catch(() => setHealth(null));

    fetchSamples()
      .then((list) => {
        if (Array.isArray(list) && list.length > 0) {
          setSamples(list);
        }
      })
      .catch(() => {});

    if (!didInitialReview.current) {
      didInitialReview.current = true;
      runReview(FALLBACK_SAMPLES[0].message, false);
    }
  }, []);

  async function runReview(textToReview, offlineOverride = forceOffline) {
    const trimmed = textToReview.trim();
    if (!trimmed) {
      setError('Paste a client message above to start reviewing.');
      return;
    }

    setError('');
    setLoading(true);
    setSlowWakeNotice(false);
    const wakeTimer = setTimeout(() => setSlowWakeNotice(true), 3500);
    try {
      const data = await reviewClientMessage(trimmed, offlineOverride);
      setReview(data);
      setBriefFields(data.brief_fields);
      setChecklist(data.checklist);
      setQuestions(data.questions);
      setSelectedQuestionIds(new Set(data.questions.map((q) => q.id)));
      setHasBriefEdits(false);
      setAuditFilter('all');
      setActiveTab('audit');
      setActiveItemId(null);
      setSelectionOrigin(null);
    } catch (err) {
      setError(err.message || 'Could not reach the BriefReady server.');
    } finally {
      clearTimeout(wakeTimer);
      setSlowWakeNotice(false);
      setLoading(false);
    }
  }

  function handleSubmit(event) {
    event.preventDefault();
    runReview(message, forceOffline);
  }

  function handleTextareaKeyDown(event) {
    if (event.isComposing) return;
    if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') {
      event.preventDefault();
      runReview(message, forceOffline);
    }
  }

  function handleLoadSample(sample) {
    setMessage(sample.message);
    runReview(sample.message, forceOffline);
  }

  function handleSelectItem(itemId, origin) {
    if (origin === 'left') {
      setActiveTab('audit');
      setAuditFilter('all');
    }
    setActiveItemId(itemId);
    setSelectionOrigin(origin);
    setScrollTrigger((n) => n + 1);
  }

  function handleFilterFromSummary(statusKey) {
    setActiveTab('audit');
    setAuditFilter((prev) => (prev === statusKey ? 'all' : statusKey));
  }

  function handleTabKeyDown(event, currentIndex) {
    let nextIndex = null;
    if (event.key === 'ArrowRight') nextIndex = (currentIndex + 1) % WORKSPACE_TABS.length;
    else if (event.key === 'ArrowLeft')
      nextIndex = (currentIndex - 1 + WORKSPACE_TABS.length) % WORKSPACE_TABS.length;
    else if (event.key === 'Home') nextIndex = 0;
    else if (event.key === 'End') nextIndex = WORKSPACE_TABS.length - 1;

    if (nextIndex !== null) {
      event.preventDefault();
      const nextTab = WORKSPACE_TABS[nextIndex];
      setActiveTab(nextTab);
      tabRefs.current[nextTab]?.focus();
    }
  }

  function handleChangeBriefField(slot, newValue) {
    setHasBriefEdits(true);
    setBriefFields((prev) =>
      prev.map((field) => (field.slot === slot ? { ...field, value: newValue } : field))
    );
  }

  function handleResetBriefEdits() {
    if (!review) return;
    setBriefFields(review.brief_fields);
    setChecklist(review.checklist);
    setHasBriefEdits(false);
  }

  function handleToggleChecklistItem(id) {
    setChecklist((prev) =>
      prev.map((item) => (item.id === id ? { ...item, checked: !item.checked } : item))
    );
  }

  function handleEditChecklistItem(id, text) {
    setHasBriefEdits(true);
    setChecklist((prev) =>
      prev.map((item) => (item.id === id ? { ...item, text, is_placeholder: false } : item))
    );
  }

  function handleAddChecklistItem(text) {
    setHasBriefEdits(true);
    setChecklist((prev) => [
      ...prev,
      {
        id: `custom-${Date.now()}`,
        text,
        slot: 'deliverables_scope',
        checked: false,
        is_placeholder: false,
        source_item_id: null,
      },
    ]);
  }

  function handleRemoveChecklistItem(id) {
    setHasBriefEdits(true);
    setChecklist((prev) => prev.filter((item) => item.id !== id));
  }

  function handleToggleQuestion(id) {
    setSelectedQuestionIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  function handleEditQuestion(id, newQuestion) {
    setQuestions((prev) =>
      prev.map((q) => (q.id === id ? { ...q, question: newQuestion } : q))
    );
  }

  function formatFullResultForCopy() {
    if (!review) return '';
    const activeQuestions = questions.filter((q) => selectedQuestionIds.has(q.id));
    const confirmedItems = review.items.filter((i) => i.status === 'confirmed');
    const unclearItems = review.items.filter((i) => i.status === 'unclear');
    const missingItems = review.items.filter((i) => i.status === 'missing');

    const lines = [
      'BRIEFREADY — VERIFIED DRAFT PROJECT BRIEF',
      `Readiness: ${review.readiness.badge} (${review.readiness.confirmed_count} confirmed, ${review.readiness.unclear_count} unclear, ${review.readiness.missing_count} missing)`,
      '',
      'ORIGINAL CLIENT MESSAGE:',
      `"${review.original_text}"`,
      '',
      'CONFIRMED REQUIREMENTS (with verified quotes):',
      ...(confirmedItems.length > 0
        ? confirmedItems.map((i) => `- ${i.summary}${i.quote ? ` — quote: "${i.quote}"` : ''}`)
        : ['- None confirmed yet']),
      '',
      'UNCLEAR WORDING (needs client clarification):',
      ...(unclearItems.length > 0
        ? unclearItems.map((i) => `- ${i.summary}${i.quote ? ` — quote: "${i.quote}"` : ''}`)
        : ['- None']),
      '',
      'DECISIONS STILL MISSING:',
      ...(missingItems.length > 0
        ? missingItems.map((i) => `- ${i.summary}`)
        : ['- None']),
      '',
      'DRAFT BRIEF (Confirmed items only; gaps marked "To be confirmed"):',
      ...briefFields.map((f) => `- ${f.label}: ${f.value || 'To be confirmed'}`),
      '',
      'DELIVERABLES CHECKLIST:',
      ...checklist.map((c) => `[${c.checked ? 'x' : ' '}] ${c.text}`),
    ];
    if (activeQuestions.length > 0) {
      lines.push('', 'QUESTIONS FOR THE CLIENT:');
      activeQuestions.forEach((q, idx) => {
        lines.push(`${idx + 1}. ${q.question}`);
      });
    }
    return lines.join('\n');
  }

  const badgeSlug = review ? review.readiness.badge.toLowerCase().replace(/\s+/g, '-') : '';
  const wordCount = message.trim() ? message.trim().split(/\s+/).length : 0;

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">
        Skip to main content
      </a>

      <header className="site-header">
        <div className="header-inner">
          <div className="brand-block">
            <div className="brand-mark" aria-hidden="true">
              BR
            </div>
            <div>
              <h1 className="brand-name">BriefReady</h1>
              <p className="brand-tagline">
                Turn messy client messages into clear briefs — without guessing.
              </p>
            </div>
          </div>

          <span
            className={`engine-pill ${
              health?.ai_configured && !forceOffline
                ? 'engine-pill--ai'
                : 'engine-pill--offline'
            }`}
          >
            <span className="engine-dot" aria-hidden="true" />
            {health?.ai_configured && !forceOffline ? 'AI + Code Rules' : 'Offline Code Rules'}
          </span>
        </div>
      </header>

      <main id="main-content" className="main-container">
        {/* Compact, friendly Paste Input */}
        <section className="panel input-panel" aria-labelledby="input-heading">
          <form onSubmit={handleSubmit} noValidate>
            <div className="input-top-row">
              <label htmlFor="client-message-input" id="input-heading" className="input-label">
                Paste a client message
              </label>

              <div className="sample-buttons" role="group" aria-label="Try an example message">
                <span className="sample-strip-label">Examples:</span>
                {samples.map((sample) => (
                  <button
                    key={sample.id}
                    type="button"
                    className={`sample-chip ${
                      message.trim() === sample.message.trim() ? 'is-current' : ''
                    }`}
                    onClick={() => handleLoadSample(sample)}
                  >
                    {SHORT_LABELS[sample.id] || sample.title}
                  </button>
                ))}
              </div>
            </div>

            <textarea
              id="client-message-input"
              name="message"
              rows={3}
              required
              aria-invalid={error ? 'true' : undefined}
              className="message-textarea"
              value={message}
              onChange={(e) => {
                setMessage(e.target.value);
                if (error) setError('');
              }}
              onKeyDown={handleTextareaKeyDown}
              placeholder="Paste any WhatsApp chat, Instagram DM, or email (English or Hinglish)..."
            />

            {slowWakeNotice && loading && (
              <div className="wake-banner" role="status">
                Waking up backend server (free-tier first load takes ~20–30s)…
              </div>
            )}

            {error && (
              <div className="error-banner" role="alert">
                {error}
              </div>
            )}

            <div className="input-actions">
              <span className="shortcut-hint">
                {wordCount} word{wordCount !== 1 ? 's' : ''}
                <span className="keyboard-only-hint">
                  {' '}· Press <kbd>Ctrl</kbd>+<kbd>Enter</kbd>
                </span>
                {' '}· Private &amp; stateless
              </span>
              <div className="action-btn-group">
                {message.trim().length > 0 && (
                  <button
                    type="button"
                    className="btn-ghost btn-compact"
                    onClick={() => {
                      setMessage('');
                      setError('');
                    }}
                  >
                    Clear
                  </button>
                )}
                <button type="submit" className="btn-primary" disabled={loading}>
                  {loading ? 'Analyzing…' : 'Analyze Request'}
                </button>
              </div>
            </div>
          </form>
        </section>

        {/* Main Working Results */}
        {review && (
          <div className="workspace-stack">
            {/* Human-Friendly Verdict & Quick Copy Bar */}
            <section className="readiness-banner" aria-label="Project readiness">
              <div className="readiness-main">
                <div className="readiness-badge-row">
                  <span className={`readiness-badge readiness-badge--${badgeSlug}`}>
                    {review.readiness.badge}
                  </span>
                  {review.readiness.blockers.length > 0 ? (
                    <p className="readiness-verdict">
                      Clarify <strong>{review.readiness.blockers.join(', ')}</strong> before quoting.
                    </p>
                  ) : (
                    <p className="readiness-verdict readiness-verdict--clear">
                      All core details are verified with client quotes — ready to start!
                    </p>
                  )}
                </div>
              </div>

              <div className="readiness-actions">
                <CopyButton
                  getText={formatFullResultForCopy}
                  label="Copy Full Brief"
                  className="btn-primary-outline btn-compact"
                />
                <button
                  type="button"
                  className="btn-ghost btn-compact"
                  aria-expanded={showAuditDetails}
                  onClick={() => setShowAuditDetails((v) => !v)}
                >
                  {showAuditDetails ? 'Hide verification' : 'How code checked this'}
                </button>
              </div>
            </section>

            {/* Compact, honest 1-line Limited Offline notice */}
            {review.mode === 'limited_offline' && (
              <div className="offline-strip" role="status">
                <span>
                  <strong>Limited Offline Mode:</strong> Running without AI — code rules still flag
                  vague words, dates, numbers, and missing slots.
                </span>
                <button
                  type="button"
                  className="inline-link-btn"
                  aria-expanded={showOfflineInfo}
                  onClick={() => setShowOfflineInfo((v) => !v)}
                >
                  {showOfflineInfo ? 'Less' : 'What this means'}
                </button>
                {showOfflineInfo && (
                  <p className="offline-strip-detail">{review.mode_notice}</p>
                )}
              </div>
            )}

            {/* Expandable Code Verification Drawer (includes technical toggle + offline switch) */}
            {showAuditDetails && (
              <section className="audit-drawer" aria-label="Code verification report">
                <div className="audit-drawer-top">
                  <div>
                    <h2 className="audit-drawer-title">4-Rule Code Verification</h2>
                    <p className="audit-drawer-sub">
                      No Confirmed label without a verified quote and concrete value.
                    </p>
                  </div>
                  <label className="offline-toggle" htmlFor="force-offline-toggle">
                    <input
                      id="force-offline-toggle"
                      type="checkbox"
                      checked={forceOffline}
                      onChange={(e) => {
                        const next = e.target.checked;
                        setForceOffline(next);
                        if (message.trim()) runReview(message, next);
                      }}
                    />
                    <span>Force offline rules only</span>
                  </label>
                </div>

                <div className="audit-metrics">
                  <div className="audit-metric">
                    <span className="audit-metric-val">{review.audit.total_proposed}</span>
                    <span className="audit-metric-lbl">Proposed claims</span>
                  </div>
                  <div className="audit-metric">
                    <span className="audit-metric-val">{review.audit.accepted_count}</span>
                    <span className="audit-metric-lbl">Quote-verified</span>
                  </div>
                  <div className="audit-metric">
                    <span className="audit-metric-val">
                      {review.audit.downgraded_by_vague_rule}
                    </span>
                    <span className="audit-metric-lbl">Vague-rule downgrades</span>
                  </div>
                  <div className="audit-metric">
                    <span className="audit-metric-val">
                      {review.audit.downgraded_by_value_rule}
                    </span>
                    <span className="audit-metric-lbl">Value-rule downgrades</span>
                  </div>
                  <div className="audit-metric">
                    <span className="audit-metric-val">
                      {review.audit.rejected_by_quote_rule}
                    </span>
                    <span className="audit-metric-lbl">Hallucinations blocked</span>
                  </div>
                </div>

                {review.audit.rejected_items.length > 0 && (
                  <div className="rejected-list">
                    <h3>Blocked unverified claims:</h3>
                    <ul>
                      {review.audit.rejected_items.map((rej, idx) => (
                        <li key={idx}>
                          <strong>{rej.slot}:</strong> “{rej.proposed_quote}” — {rej.reason}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </section>
            )}

            {/* Persistent Split-Screen Workbench: Left = Original Message, Right = 3-Step Tabs */}
            <div className="split-screen">
              <OriginalMessagePane
                originalText={review.original_text}
                items={review.items}
                readiness={review.readiness}
                activeItemId={activeItemId}
                scrollTrigger={scrollTrigger}
                onSelectItem={handleSelectItem}
                onFilterFromSummary={handleFilterFromSummary}
              />

              <section className="panel workspace-tabs-panel" aria-label="Brief review steps">
                <div
                  className="workspace-tablist"
                  role="tablist"
                  aria-label="Review workflow steps"
                >
                  <button
                    ref={(el) => (tabRefs.current.audit = el)}
                    type="button"
                    role="tab"
                    id="tab-audit"
                    className="workspace-tab"
                    aria-selected={activeTab === 'audit'}
                    tabIndex={activeTab === 'audit' ? 0 : -1}
                    onClick={() => {
                      setActiveTab('audit');
                      tabRefs.current.audit?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
                    }}
                    onKeyDown={(e) => handleTabKeyDown(e, 0)}
                  >
                    <span className="tab-step-num" aria-hidden="true">1</span>
                    <span className="tab-label-long">Audit &amp; Gaps</span>
                    <span className="tab-label-short" aria-hidden="true">Audit</span>
                    <span className="tab-count-badge">
                      {review.readiness.confirmed_count +
                        review.readiness.unclear_count +
                        review.readiness.missing_count}
                    </span>
                  </button>

                  <button
                    ref={(el) => (tabRefs.current.brief = el)}
                    type="button"
                    role="tab"
                    id="tab-brief"
                    className="workspace-tab"
                    aria-selected={activeTab === 'brief'}
                    tabIndex={activeTab === 'brief' ? 0 : -1}
                    onClick={() => {
                      setActiveTab('brief');
                      tabRefs.current.brief?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
                    }}
                    onKeyDown={(e) => handleTabKeyDown(e, 1)}
                  >
                    <span className="tab-step-num" aria-hidden="true">2</span>
                    <span className="tab-label-long">Draft Brief &amp; Checklist</span>
                    <span className="tab-label-short" aria-hidden="true">Brief</span>
                    <span className="tab-count-badge">{checklist.length}</span>
                  </button>

                  <button
                    ref={(el) => (tabRefs.current.questions = el)}
                    type="button"
                    role="tab"
                    id="tab-questions"
                    className="workspace-tab"
                    aria-selected={activeTab === 'questions'}
                    tabIndex={activeTab === 'questions' ? 0 : -1}
                    onClick={() => {
                      setActiveTab('questions');
                      tabRefs.current.questions?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
                    }}
                    onKeyDown={(e) => handleTabKeyDown(e, 2)}
                  >
                    <span className="tab-step-num" aria-hidden="true">3</span>
                    <span className="tab-label-long">Client Questions</span>
                    <span className="tab-label-short" aria-hidden="true">Questions</span>
                    <span
                      className={`tab-count-badge ${
                        questions.length > 0 ? 'tab-count-badge--alert' : ''
                      }`}
                    >
                      {questions.length}
                    </span>
                  </button>
                </div>

                <div
                  role="tabpanel"
                  aria-labelledby="tab-audit"
                  hidden={activeTab !== 'audit'}
                  className="workspace-tabpanel"
                >
                  <ReviewPane
                    slots={review.slots}
                    readiness={review.readiness}
                    activeItemId={activeItemId}
                    scrollTrigger={scrollTrigger}
                    selectionOrigin={selectionOrigin}
                    filter={auditFilter}
                    showTechnicalDetails={showAuditDetails}
                    onChangeFilter={setAuditFilter}
                    onSelectItem={handleSelectItem}
                    onNextStep={() => setActiveTab('brief')}
                  />
                </div>

                <div
                  role="tabpanel"
                  aria-labelledby="tab-brief"
                  hidden={activeTab !== 'brief'}
                  className="workspace-tabpanel"
                >
                  <EditableBriefPane
                    briefFields={briefFields}
                    checklist={checklist}
                    readiness={review.readiness}
                    hasEdits={hasBriefEdits}
                    questionCount={questions.length}
                    onChangeBriefField={handleChangeBriefField}
                    onToggleChecklistItem={handleToggleChecklistItem}
                    onEditChecklistItem={handleEditChecklistItem}
                    onAddChecklistItem={handleAddChecklistItem}
                    onRemoveChecklistItem={handleRemoveChecklistItem}
                    onResetEdits={handleResetBriefEdits}
                    onPrevStep={() => setActiveTab('audit')}
                    onNextStep={() => setActiveTab('questions')}
                  />
                </div>

                <div
                  role="tabpanel"
                  aria-labelledby="tab-questions"
                  hidden={activeTab !== 'questions'}
                  className="workspace-tabpanel"
                >
                  <QuestionsPane
                    questions={questions}
                    selectedQuestionIds={selectedQuestionIds}
                    onToggleQuestion={handleToggleQuestion}
                    onEditQuestion={handleEditQuestion}
                    onPrevStep={() => setActiveTab('brief')}
                  />
                </div>
              </section>
            </div>
          </div>
        )}
      </main>

      <footer className="site-footer">
        <div className="footer-inner">
          <span>
            <strong>BriefReady</strong> · Team StackUp (Shruti Mishra)
          </span>
          <span>No claim without a real quote · No Confirmed label without a concrete value</span>
        </div>
      </footer>
    </div>
  );
}
