import { useEffect, useRef, useState } from 'react';
import {
  exportSignOffPdf,
  fetchHealth,
  fetchProfiles,
  fetchSamples,
  ingestClientReply,
  reviewClientMessage,
} from './api';
import BenchmarkModal from './components/BenchmarkModal';
import CopyButton from './components/CopyButton';
import EditableBriefPane from './components/EditableBriefPane';
import OriginalMessagePane from './components/OriginalMessagePane';
import QuestionsPane from './components/QuestionsPane';
import ReplyClosurePanel from './components/ReplyClosurePanel';
import ReviewPane from './components/ReviewPane';

const STORAGE_KEY = 'briefready_session_v3';

const SHORT_LABELS = {
  'cake-shop': 'Cake shop site',
  'conflict-thread': 'Conflict thread (3 msgs)',
  'hinglish-whatsapp': 'Hinglish WhatsApp',
  'promo-video': 'Reels video',
  'copywriting-saas': 'SaaS copy',
  'detailed-ready': 'Detailed brief',
  'ultra-short': '3-word edge case',
};

const FALLBACK_PROFILES = [
  { id: 'auto', label: 'General (Auto)', short_label: 'Auto' },
  { id: 'web_app', label: 'Web / App', short_label: 'Web / App' },
  { id: 'branding', label: 'Branding / Design', short_label: 'Branding' },
  { id: 'video', label: 'Video / Reels', short_label: 'Video' },
  { id: 'copywriting', label: 'Copywriting', short_label: 'Copywriting' },
];

const FALLBACK_SAMPLES = [
  {
    id: 'cake-shop',
    title: 'Cake shop site',
    tag: 'Website',
    profile: 'web_app',
    is_thread: false,
    message:
      'Hi, I need a modern 5-page website for my cake shop with online ordering. I will send my logo. Want it done quickly.',
    sample_reply:
      'Target launch date is 28 January. Customers should pay via UPI and card, and I will manage orders. I will send all text, cake photos, and hosting details. Budget is ₹32,000 with 2 rounds of revisions.',
  },
  {
    id: 'conflict-thread',
    title: 'Conflict thread (3 msgs)',
    tag: 'Thread',
    profile: 'web_app',
    is_thread: true,
    message:
      '[10:12 AM] Client: Hi! Keep it a simple 1-page site for our bakery, budget ₹15,000. Need it by 25 January.\n[10:19 AM] Client: Oh also add a blog, user login, and online checkout please.\n[10:27 AM] Client: Actually let\'s make it 5 pages and launch before 10 January. We can stretch budget to ₹28,000.',
    sample_reply:
      'Good catch — let\'s lock in a 5-page site with blog and online checkout (UPI and card), final deadline 25 January, budget ₹28,000, and I will provide all text, photos, and hosting. 2 rounds of revisions works.',
  },
  {
    id: 'hinglish-whatsapp',
    title: 'Hinglish WhatsApp',
    tag: 'Hinglish',
    profile: 'web_app',
    is_thread: false,
    message:
      'Bhai ek simple sa portfolio website chahiye for my photography studio, 3 pages enough hai with contact form and WhatsApp button. Budget sasta rakhna, aur thoda jaldi chahiye, baaki details baad mein dekh lenge.',
    sample_reply:
      'Deadline 18 February rakh lo, budget ₹18,000 final hai. I will send all studio photos, text, and domain hosting. 2 rounds of revisions.',
  },
];

const WORKSPACE_TABS = ['audit', 'brief', 'questions'];

function createDefaultThreadDraft() {
  return [
    {
      id: 'draft-1',
      sender: 'Client',
      timestamp: '10:12 AM',
      text: 'Keep it a simple 1-page site for our bakery, budget ₹15,000. Need it by 25 January.',
    },
    {
      id: 'draft-2',
      sender: 'Client',
      timestamp: '10:19 AM',
      text: 'Oh also add a blog, user login, and online checkout please.',
    },
  ];
}

export default function App() {
  const [health, setHealth] = useState(null);
  const [samples, setSamples] = useState(FALLBACK_SAMPLES);
  const [profiles, setProfiles] = useState(FALLBACK_PROFILES);

  // Input mode: 'paste' (single or pasted WhatsApp thread) | 'thread' (structured message cards)
  const [inputMode, setInputMode] = useState('paste');
  const [message, setMessage] = useState(FALLBACK_SAMPLES[0].message);
  const [threadDraft, setThreadDraft] = useState(createDefaultThreadDraft);
  const [selectedProfile, setSelectedProfile] = useState('auto');
  const [forceOffline, setForceOffline] = useState(false);

  const [loading, setLoading] = useState(false);
  const [replyLoading, setReplyLoading] = useState(false);
  const [exportingPdf, setExportingPdf] = useState(false);
  const [slowWakeNotice, setSlowWakeNotice] = useState(false);
  const [error, setError] = useState('');
  const [review, setReview] = useState(null);

  // Guided right-pane tab state
  const [activeTab, setActiveTab] = useState('audit'); // 'audit' | 'brief' | 'questions'
  const [auditFilter, setAuditFilter] = useState('all');
  const [tone, setTone] = useState('casual'); // 'casual' | 'formal'

  // Editable outputs + provenance
  const [briefFields, setBriefFields] = useState([]);
  const [checklist, setChecklist] = useState([]);
  const [questions, setQuestions] = useState([]);
  const [selectedQuestionIds, setSelectedQuestionIds] = useState(new Set());
  const [hasBriefEdits, setHasBriefEdits] = useState(false);
  const [userEditedSlots, setUserEditedSlots] = useState({});

  // Stage-2 Client Reply panel state
  const [showReplyPanel, setShowReplyPanel] = useState(false);
  const [replyText, setReplyText] = useState('');

  // Split-screen quote & conflict focus state
  const [activeItemId, setActiveItemId] = useState(null);
  const [activeConflictId, setActiveConflictId] = useState(null);
  const [selectionOrigin, setSelectionOrigin] = useState(null);
  const [scrollTrigger, setScrollTrigger] = useState(0);

  // Drawers & Modals
  const [showAuditDetails, setShowAuditDetails] = useState(false);
  const [showOfflineInfo, setShowOfflineInfo] = useState(false);
  const [showBenchmarkModal, setShowBenchmarkModal] = useState(false);

  const didInitialLoad = useRef(false);
  const tabRefs = useRef({});

  function applyReviewData(data, { switchTab = 'audit', keepEdits = false } = {}) {
    setReview(data);
    setBriefFields(data.brief_fields);
    setChecklist(data.checklist);
    setQuestions(
      data.questions.map((q) => ({
        ...q,
        question:
          tone === 'formal'
            ? q.formal_question || q.question
            : q.casual_question || q.question,
      }))
    );
    setSelectedQuestionIds(new Set(data.questions.map((q) => q.id)));
    if (!keepEdits) {
      setHasBriefEdits(false);
      setUserEditedSlots({});
    }
    setAuditFilter('all');
    if (switchTab) setActiveTab(switchTab);
    setActiveItemId(null);
    setActiveConflictId(null);
    setSelectionOrigin(null);
  }

  // Restore saved session on load, or auto-run default Cake Shop example
  useEffect(() => {
    fetchHealth()
      .then((data) => setHealth(data))
      .catch(() => setHealth(null));

    fetchSamples()
      .then((list) => {
        if (Array.isArray(list) && list.length > 0) setSamples(list);
      })
      .catch(() => {});

    fetchProfiles()
      .then((list) => {
        if (Array.isArray(list) && list.length > 0) setProfiles(list);
      })
      .catch(() => {});

    if (!didInitialLoad.current) {
      didInitialLoad.current = true;
      try {
        const savedRaw = localStorage.getItem(STORAGE_KEY);
        if (savedRaw) {
          const saved = JSON.parse(savedRaw);
          const isStaleOfflineWithoutEdits =
            saved?.review?.mode === 'limited_offline' && !saved?.hasBriefEdits;
          if (saved?.review && Array.isArray(saved.briefFields) && !isStaleOfflineWithoutEdits) {
            setMessage(saved.message || FALLBACK_SAMPLES[0].message);
            setSelectedProfile(saved.selectedProfile || 'auto');
            setTone(saved.tone || 'casual');
            setReview(saved.review);
            setBriefFields(saved.briefFields);
            setChecklist(saved.checklist || saved.review.checklist);
            setQuestions(saved.questions || saved.review.questions);
            setSelectedQuestionIds(
              new Set(saved.selectedQuestionIds || (saved.questions || []).map((q) => q.id))
            );
            setHasBriefEdits(Boolean(saved.hasBriefEdits));
            setUserEditedSlots(saved.userEditedSlots || {});
            return;
          }
        }
      } catch {
        // ignore storage errors
      }
      runReview(FALLBACK_SAMPLES[0].message, { forceOfflineOverride: false, profileOverride: 'auto' });
    }
  }, []);

  // Persist current session to localStorage so page refresh never loses manual edits
  useEffect(() => {
    if (!review) return;
    try {
      localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({
          message,
          selectedProfile,
          tone,
          review,
          briefFields,
          checklist,
          questions,
          selectedQuestionIds: Array.from(selectedQuestionIds),
          hasBriefEdits,
          userEditedSlots,
        })
      );
    } catch {
      // ignore quota/private mode errors
    }
  }, [
    message,
    selectedProfile,
    tone,
    review,
    briefFields,
    checklist,
    questions,
    selectedQuestionIds,
    hasBriefEdits,
    userEditedSlots,
  ]);

  async function runReview(
    textToReview,
    {
      forceOfflineOverride = forceOffline,
      profileOverride = selectedProfile,
      explicitMessages = null,
    } = {}
  ) {
    const hasExplicit = Array.isArray(explicitMessages) && explicitMessages.length > 0;
    const trimmed = (textToReview || '').trim();
    if (!hasExplicit && !trimmed) {
      setError('Paste a client message (or add messages in Thread Builder) to start reviewing.');
      return;
    }

    setError('');
    setLoading(true);
    setSlowWakeNotice(false);
    const wakeTimer = setTimeout(() => setSlowWakeNotice(true), 3500);
    try {
      const data = await reviewClientMessage(trimmed, {
        forceOffline: forceOfflineOverride,
        profile: profileOverride,
        messages: hasExplicit ? explicitMessages : null,
      });
      applyReviewData(data, { switchTab: 'audit', keepEdits: false });
      setShowReplyPanel(false);
      setReplyText('');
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
    if (inputMode === 'thread') {
      const validMsgs = threadDraft
        .map((m) => ({
          sender: m.sender.trim() || 'Client',
          timestamp: m.timestamp.trim() || null,
          text: m.text.trim(),
          source: 'initial_message',
        }))
        .filter((m) => m.text.length > 0);
      if (validMsgs.length === 0) {
        setError('Add at least one message in Thread Builder to analyze.');
        return;
      }
      runReview('', { explicitMessages: validMsgs });
    } else {
      runReview(message);
    }
  }

  function handleTextareaKeyDown(event) {
    if (event.isComposing) return;
    if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') {
      event.preventDefault();
      runReview(message);
    }
  }

  function handleLoadSample(sample) {
    const nextProfile = sample.profile || 'auto';
    setInputMode('paste');
    setMessage(sample.message);
    setSelectedProfile(nextProfile);
    runReview(sample.message, { profileOverride: nextProfile });
  }

  function handleSelectProfile(profileId) {
    setSelectedProfile(profileId);
    if (inputMode === 'thread') {
      const validMsgs = threadDraft
        .map((m) => ({
          sender: m.sender.trim() || 'Client',
          timestamp: m.timestamp.trim() || null,
          text: m.text.trim(),
          source: 'initial_message',
        }))
        .filter((m) => m.text.length > 0);
      if (validMsgs.length > 0) {
        runReview('', { explicitMessages: validMsgs, profileOverride: profileId });
      }
    } else if (message.trim()) {
      runReview(message, { profileOverride: profileId });
    }
  }

  async function handleSubmitClientReply() {
    if (!review || !replyText.trim()) return;
    setError('');
    setReplyLoading(true);
    try {
      const existingMsgs =
        review.messages && review.messages.length > 0
          ? review.messages.map((m) => ({
              sender: m.sender,
              timestamp: m.timestamp,
              text: m.text,
              source: m.source,
            }))
          : null;

      const updated = await ingestClientReply({
        originalText: review.original_text,
        messages: existingMsgs,
        replyText: replyText.trim(),
        replySender: 'Client Reply',
        replyTimestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        profile: selectedProfile,
        forceOffline,
        userEditedFields: userEditedSlots,
      });

      applyReviewData(updated, { switchTab: 'brief', keepEdits: true });
      setReplyText('');
      setShowReplyPanel(false);
    } catch (err) {
      setError(err.message || 'Could not re-ingest client reply.');
    } finally {
      setReplyLoading(false);
    }
  }

  function handleSelectItem(itemId, origin) {
    if (origin === 'left') {
      setActiveTab('audit');
      setAuditFilter('all');
    }
    setActiveConflictId(null);
    setActiveItemId(itemId);
    setSelectionOrigin(origin);
    setScrollTrigger((n) => n + 1);
  }

  function handleSelectConflict(conflictId, origin) {
    if (origin === 'left') {
      setActiveTab('audit');
      setAuditFilter('all');
    }
    setActiveItemId(null);
    setActiveConflictId(conflictId);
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
    setUserEditedSlots((prev) => ({ ...prev, [slot]: newValue }));
    setBriefFields((prev) =>
      prev.map((field) =>
        field.slot === slot
          ? {
              ...field,
              value: newValue,
              provenance:
                !newValue.trim() || newValue.trim() === 'To be confirmed'
                  ? 'missing'
                  : 'user_edited',
            }
          : field
      )
    );
  }

  function handleResetBriefEdits() {
    if (!review) return;
    setBriefFields(review.brief_fields);
    setChecklist(review.checklist);
    setHasBriefEdits(false);
    setUserEditedSlots({});
  }

  function handleToggleChecklistItem(id) {
    setChecklist((prev) =>
      prev.map((item) => (item.id === id ? { ...item, checked: !item.checked } : item))
    );
  }

  function handleEditChecklistItem(id, text) {
    setHasBriefEdits(true);
    setChecklist((prev) =>
      prev.map((item) =>
        item.id === id ? { ...item, text, is_placeholder: false, provenance: 'user_edited' } : item
      )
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
        provenance: 'user_edited',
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
      prev.map((q) => (q.id === id ? { ...q, question: newQuestion, _edited: true } : q))
    );
  }

  function handleChangeTone(nextTone) {
    setTone(nextTone);
    setQuestions((prev) =>
      prev.map((q) => {
        if (q._edited) return q;
        return {
          ...q,
          question:
            nextTone === 'formal'
              ? q.formal_question || q.question
              : q.casual_question || q.question,
        };
      })
    );
  }

  function buildMarkdownDocument() {
    if (!review) return '';
    const activeQuestions = questions.filter((q) => selectedQuestionIds.has(q.id));
    const provLabels = {
      initial_message: 'Verified: Initial Message',
      client_reply: 'Verified: Client Reply',
      user_edited: 'User-Edited',
      missing: 'Needs Answer',
    };

    const lines = [
      '# Verified Project Brief (BriefReady)',
      '',
      `- **Profile:** ${review.profile_label || 'General (Auto)'}`,
      `- **Readiness:** ${review.readiness.badge} (${review.readiness.confirmed_count} confirmed, ${review.readiness.unclear_count} unclear, ${review.readiness.missing_count} missing, ${review.readiness.conflict_count || 0} conflicts)`,
      `- **Open Blockers:** ${review.readiness.blockers.length > 0 ? review.readiness.blockers.join(', ') : 'None'}`,
      '',
    ];

    if (review.conflicts && review.conflicts.length > 0) {
      lines.push('## Contradictions / Conflicts to Reconcile', '');
      for (const c of review.conflicts) {
        lines.push(`- **${c.title}:** "${c.quote_a}" vs. "${c.quote_b}" — ${c.explanation}`);
      }
      lines.push('');
    }

    lines.push('## Draft Brief (with Provenance)', '');
    for (const f of briefFields) {
      const prov = provLabels[f.provenance] || 'Needs Answer';
      const quotes =
        f.source_quotes && f.source_quotes.length > 0 && f.provenance !== 'user_edited'
          ? ` — *Quotes: ${f.source_quotes.map((q) => `"${q}"`).join(', ')}*`
          : '';
      lines.push(`- **${f.label}** \`[${prov}]\`: ${f.value || 'To be confirmed'}${quotes}`);
    }

    lines.push('', '## Deliverables Checklist', '');
    for (const c of checklist) {
      lines.push(`- [${c.checked ? 'x' : ' '}] ${c.text}`);
    }

    if (activeQuestions.length > 0) {
      lines.push('', `## Follow-Up Questions (${tone === 'formal' ? 'Formal / Email' : 'Casual / WhatsApp'})`, '');
      activeQuestions.forEach((q, idx) => {
        lines.push(`${idx + 1}. ${q.question}`);
      });
    }

    lines.push('', '## Verbatim Client Evidence', '');
    if (review.messages && review.messages.length > 1) {
      for (const m of review.messages) {
        const tag = m.source === 'client_reply' ? `Client Reply ${m.index}` : `Msg ${m.index}`;
        lines.push(`> **${tag} · ${m.sender}${m.timestamp ? ` (${m.timestamp})` : ''}:** ${m.text}`);
        lines.push('');
      }
    } else {
      lines.push(`> ${review.original_text}`);
    }

    return lines.join('\n');
  }

  function handleDownloadMarkdown() {
    const md = buildMarkdownDocument();
    if (!md) return;
    const blob = new Blob([md], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'BriefReady_Verified_Project_Brief.md';
    a.click();
    URL.revokeObjectURL(url);
  }

  async function handleExportPdf() {
    if (!review || exportingPdf) return;
    setExportingPdf(true);
    setError('');
    try {
      const activeQuestions = questions.filter((q) => selectedQuestionIds.has(q.id));
      const goalField = briefFields.find((f) => f.slot === 'project_goal');
      const projectTitle =
        goalField && goalField.value && goalField.value !== 'To be confirmed'
          ? goalField.value.replace(/^Project:\s*/i, '').slice(0, 100)
          : 'Verified Project Brief';

      const blob = await exportSignOffPdf({
        project_title: projectTitle,
        profile_label: review.profile_label || 'General (Auto)',
        tone,
        original_text: review.original_text,
        messages: review.messages || [],
        readiness: review.readiness,
        brief_fields: briefFields,
        checklist,
        questions: activeQuestions,
        conflicts: review.conflicts || [],
        items: review.items || [],
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'BriefReady_Client_SignOff_Brief.pdf';
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err.message || 'Could not export Sign-Off PDF.');
    } finally {
      setExportingPdf(false);
    }
  }

  function formatFullResultForCopy() {
    if (!review) return '';
    const activeQuestions = questions.filter((q) => selectedQuestionIds.has(q.id));
    const confirmedItems = review.items.filter((i) => i.status === 'confirmed');
    const unclearItems = review.items.filter((i) => i.status === 'unclear');
    const missingItems = review.items.filter((i) => i.status === 'missing');

    const lines = [
      'BRIEFREADY — VERIFIED DRAFT PROJECT BRIEF',
      `Profile: ${review.profile_label || 'General (Auto)'}`,
      `Readiness: ${review.readiness.badge} (${review.readiness.confirmed_count} confirmed, ${review.readiness.unclear_count} unclear, ${review.readiness.missing_count} missing${review.readiness.conflict_count ? `, ${review.readiness.conflict_count} conflicts` : ''})`,
      '',
      'ORIGINAL CLIENT MESSAGE:',
      `"${review.original_text}"`,
    ];

    if (review.conflicts && review.conflicts.length > 0) {
      lines.push('', 'CONTRADICTIONS / CONFLICTS:');
      for (const c of review.conflicts) {
        lines.push(`- ${c.title}: "${c.quote_a}" vs. "${c.quote_b}"`);
      }
    }

    lines.push(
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
      ...briefFields.map((f) => `- ${f.label}: ${f.value || 'To be confirmed'} [${f.provenance}]`),
      '',
      'DELIVERABLES CHECKLIST:',
      ...checklist.map((c) => `[${c.checked ? 'x' : ' '}] ${c.text}`)
    );

    if (activeQuestions.length > 0) {
      lines.push('', 'QUESTIONS FOR THE CLIENT:');
      activeQuestions.forEach((q, idx) => {
        lines.push(`${idx + 1}. ${q.question}`);
      });
    }
    return lines.join('\n');
  }

  const currentSample = samples.find((s) => s.message.trim() === message.trim());
  const badgeSlug = review ? review.readiness.badge.toLowerCase().replace(/\s+/g, '-') : '';
  const wordCount =
    inputMode === 'thread'
      ? threadDraft
          .map((m) => m.text)
          .join(' ')
          .trim()
          .split(/\s+/)
          .filter(Boolean).length
      : message.trim()
        ? message.trim().split(/\s+/).length
        : 0;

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
                Turn messy client messages &amp; threads into verified briefs — without guessing.
              </p>
            </div>
          </div>

          <div className="header-right-pills">
            <button
              type="button"
              className="benchmark-trigger-pill"
              onClick={() => setShowBenchmarkModal(true)}
            >
              <span className="bench-pill-dot" aria-hidden="true" />
              20-Case Benchmark
            </button>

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
        </div>
      </header>

      <main id="main-content" className="main-container">
        {/* Paste / Thread Input + Profile Selector */}
        <section className="panel input-panel" aria-labelledby="input-heading">
          <form onSubmit={handleSubmit} noValidate>
            <div className="input-top-row">
              <div className="input-mode-row">
                <label htmlFor="client-message-input" id="input-heading" className="input-label">
                  Client request
                </label>
                <div className="view-switcher" role="group" aria-label="Input mode">
                  <button
                    type="button"
                    className={`view-switch-btn ${inputMode === 'paste' ? 'is-selected' : ''}`}
                    aria-pressed={inputMode === 'paste'}
                    onClick={() => setInputMode('paste')}
                  >
                    Paste / Auto-Thread
                  </button>
                  <button
                    type="button"
                    className={`view-switch-btn ${inputMode === 'thread' ? 'is-selected' : ''}`}
                    aria-pressed={inputMode === 'thread'}
                    onClick={() => setInputMode('thread')}
                  >
                    Thread Builder ({threadDraft.length})
                  </button>
                </div>
              </div>

              <div className="sample-buttons" role="group" aria-label="Try an example message">
                <span className="sample-strip-label">Examples:</span>
                {samples.map((sample) => (
                  <button
                    key={sample.id}
                    type="button"
                    className={`sample-chip ${
                      sample.is_thread ? 'sample-chip--thread' : ''
                    } ${message.trim() === sample.message.trim() && inputMode === 'paste' ? 'is-current' : ''}`}
                    onClick={() => handleLoadSample(sample)}
                  >
                    {SHORT_LABELS[sample.id] || sample.title}
                  </button>
                ))}
              </div>
            </div>

            {/* Project-Type Audit Profile Bar */}
            <div className="profile-bar" role="group" aria-label="Project-type audit profile">
              <span className="profile-bar-label">Audit Profile:</span>
              <div className="profile-pills">
                {profiles.map((prof) => (
                  <button
                    key={prof.id}
                    type="button"
                    className={`profile-pill ${selectedProfile === prof.id ? 'is-selected' : ''}`}
                    aria-pressed={selectedProfile === prof.id}
                    onClick={() => handleSelectProfile(prof.id)}
                  >
                    {prof.short_label || prof.label}
                  </button>
                ))}
              </div>
              {review?.suggested_profile && selectedProfile === 'auto' && (
                <button
                  type="button"
                  className="suggested-profile-chip"
                  onClick={() => handleSelectProfile(review.suggested_profile)}
                >
                  Suggested:{' '}
                  {profiles.find((p) => p.id === review.suggested_profile)?.label ||
                    review.suggested_profile}{' '}
                  — Apply
                </button>
              )}
            </div>

            {inputMode === 'paste' ? (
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
                placeholder="Paste any WhatsApp chat, multi-message thread ([10:12 AM] Client: ...), Instagram DM, or email (English or Hinglish)..."
              />
            ) : (
              <div className="thread-builder">
                {threadDraft.map((msg, idx) => (
                  <div key={msg.id} className="thread-builder-row">
                    <div className="thread-builder-meta">
                      <span className="thread-builder-num">Msg {idx + 1}</span>
                      <input
                        id={`thread-sender-${msg.id}`}
                        name={`thread-sender-${idx}`}
                        type="text"
                        className="thread-meta-input"
                        value={msg.sender}
                        aria-label={`Message ${idx + 1} sender`}
                        placeholder="Sender"
                        onChange={(e) =>
                          setThreadDraft((prev) =>
                            prev.map((m) =>
                              m.id === msg.id ? { ...m, sender: e.target.value } : m
                            )
                          )
                        }
                      />
                      <input
                        id={`thread-ts-${msg.id}`}
                        name={`thread-ts-${idx}`}
                        type="text"
                        className="thread-meta-input thread-meta-input--ts"
                        value={msg.timestamp}
                        aria-label={`Message ${idx + 1} timestamp`}
                        placeholder="Time (e.g. 10:15 AM)"
                        onChange={(e) =>
                          setThreadDraft((prev) =>
                            prev.map((m) =>
                              m.id === msg.id ? { ...m, timestamp: e.target.value } : m
                            )
                          )
                        }
                      />
                      {threadDraft.length > 1 && (
                        <button
                          type="button"
                          className="icon-remove-btn"
                          aria-label={`Remove message ${idx + 1}`}
                          onClick={() =>
                            setThreadDraft((prev) => prev.filter((m) => m.id !== msg.id))
                          }
                        >
                          ×
                        </button>
                      )}
                    </div>
                    <textarea
                      id={`thread-body-${msg.id}`}
                      name={`thread-body-${idx}`}
                      rows={2}
                      className="message-textarea thread-builder-textarea"
                      value={msg.text}
                      aria-label={`Message ${idx + 1} text`}
                      placeholder="Paste client message..."
                      onChange={(e) =>
                        setThreadDraft((prev) =>
                          prev.map((m) => (m.id === msg.id ? { ...m, text: e.target.value } : m))
                        )
                      }
                    />
                  </div>
                ))}
                <button
                  type="button"
                  className="btn-secondary btn-compact"
                  onClick={() =>
                    setThreadDraft((prev) => [
                      ...prev,
                      {
                        id: `draft-${Date.now()}`,
                        sender: 'Client',
                        timestamp: '',
                        text: '',
                      },
                    ])
                  }
                >
                  + Add Follow-Up Message
                </button>
              </div>
            )}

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
                {' '}· Auto-saved locally
              </span>
              <div className="action-btn-group">
                {((inputMode === 'paste' && message.trim().length > 0) || hasBriefEdits) && (
                  <button
                    type="button"
                    className="btn-ghost btn-compact"
                    onClick={() => {
                      setMessage('');
                      setError('');
                      setShowReplyPanel(false);
                      try {
                        localStorage.removeItem(STORAGE_KEY);
                      } catch {
                        // ignore
                      }
                    }}
                  >
                    Clear
                  </button>
                )}
                <button type="submit" className="btn-primary" disabled={loading}>
                  {loading ? 'Analyzing…' : inputMode === 'thread' ? 'Analyze Thread' : 'Analyze Request'}
                </button>
              </div>
            </div>
          </form>
        </section>

        {/* Main Working Results */}
        {review && (
          <div className="workspace-stack">
            {/* Human-Friendly Verdict & Quick Actions Bar */}
            <section className="readiness-banner" aria-label="Project readiness">
              <div className="readiness-main">
                <div className="readiness-badge-row">
                  <span className={`readiness-badge readiness-badge--${badgeSlug}`}>
                    {review.readiness.badge}
                  </span>
                  {review.readiness.conflict_count > 0 && (
                    <span className="conflict-alert-pill">
                      ⚡ {review.readiness.conflict_count} Conflict
                      {review.readiness.conflict_count !== 1 ? 's' : ''}
                    </span>
                  )}
                  {review.readiness.blockers.length > 0 ? (
                    <p className="readiness-verdict">
                      Clarify <strong>{review.readiness.blockers.join(', ')}</strong> before quoting.
                    </p>
                  ) : review.readiness.badge === 'Ready for kickoff' ? (
                    <p className="readiness-verdict readiness-verdict--clear">
                      All core details are verified with client quotes — ready for sign-off!
                    </p>
                  ) : (
                    <p className="readiness-verdict">
                      Core blockers cleared — clarify remaining unclear wording ({review.readiness.unclear_count}) or minor gaps before final sign-off.
                    </p>
                  )}
                </div>
              </div>

              <div className="readiness-actions">
                <button
                  type="button"
                  className="btn-primary-outline btn-compact"
                  aria-expanded={showReplyPanel}
                  onClick={() => setShowReplyPanel((v) => !v)}
                >
                  {showReplyPanel ? 'Hide Reply Box' : '+ Paste Client Reply'}
                </button>
                <CopyButton
                  getText={formatFullResultForCopy}
                  label="Copy Full Brief"
                  className="btn-secondary btn-compact"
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

            {/* Stage-2 Client Reply Re-Ingestion Drawer */}
            {showReplyPanel && (
              <ReplyClosurePanel
                replyText={replyText}
                replyLoading={replyLoading}
                sampleReply={currentSample?.sample_reply || null}
                onChangeReplyText={setReplyText}
                onUseSampleReply={(txt) => setReplyText(txt)}
                onSubmitReply={handleSubmitClientReply}
                onClose={() => setShowReplyPanel(false)}
              />
            )}

            {/* Compact, honest 1-line Limited Offline notice */}
            {review.mode === 'limited_offline' && (
              <div className="offline-strip" role="status">
                <span>
                  <strong>Limited Offline Mode:</strong> Running without AI — deterministic code rules
                  still flag vague words, dates, numbers, cross-message conflicts, and missing slots.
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

            {/* Expandable Code Verification Drawer */}
            {showAuditDetails && (
              <section className="audit-drawer" aria-label="Code verification report">
                <div className="audit-drawer-top">
                  <div>
                    <h2 className="audit-drawer-title">
                      4-Rule Code Verification + Conflict Engine ({review.profile_label})
                    </h2>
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
                        if (message.trim()) runReview(message, { forceOfflineOverride: next });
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
                      {review.audit.conflicts_detected || 0}
                    </span>
                    <span className="audit-metric-lbl">Conflicts caught</span>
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

            {/* Persistent Split-Screen Workbench: Left = Original Message / Thread, Right = 3-Step Tabs */}
            <div className="split-screen">
              <OriginalMessagePane
                originalText={review.original_text}
                messages={review.messages}
                items={review.items}
                conflicts={review.conflicts || []}
                readiness={review.readiness}
                activeItemId={activeItemId}
                activeConflictId={activeConflictId}
                scrollTrigger={scrollTrigger}
                onSelectItem={handleSelectItem}
                onSelectConflict={handleSelectConflict}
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
                        review.readiness.missing_count +
                        (review.readiness.conflict_count || 0)}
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
                    <span className="tab-label-long">Draft Brief &amp; Export</span>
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
                    conflicts={review.conflicts || []}
                    readiness={review.readiness}
                    activeItemId={activeItemId}
                    activeConflictId={activeConflictId}
                    scrollTrigger={scrollTrigger}
                    selectionOrigin={selectionOrigin}
                    filter={auditFilter}
                    showTechnicalDetails={showAuditDetails}
                    onChangeFilter={setAuditFilter}
                    onSelectItem={handleSelectItem}
                    onSelectConflict={handleSelectConflict}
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
                    replyDiff={review.reply_diff}
                    hasEdits={hasBriefEdits}
                    questionCount={questions.length}
                    exportingPdf={exportingPdf}
                    onChangeBriefField={handleChangeBriefField}
                    onToggleChecklistItem={handleToggleChecklistItem}
                    onEditChecklistItem={handleEditChecklistItem}
                    onAddChecklistItem={handleAddChecklistItem}
                    onRemoveChecklistItem={handleRemoveChecklistItem}
                    onResetEdits={handleResetBriefEdits}
                    onDownloadMarkdown={handleDownloadMarkdown}
                    onExportPdf={handleExportPdf}
                    onOpenReplyPanel={() => setShowReplyPanel(true)}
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
                    tone={tone}
                    onChangeTone={handleChangeTone}
                    onToggleQuestion={handleToggleQuestion}
                    onEditQuestion={handleEditQuestion}
                    onOpenReplyPanel={() => setShowReplyPanel(true)}
                    onPrevStep={() => setActiveTab('brief')}
                  />
                </div>
              </section>
            </div>
          </div>
        )}
      </main>

      <BenchmarkModal open={showBenchmarkModal} onClose={() => setShowBenchmarkModal(false)} />

      <footer className="site-footer">
        <div className="footer-inner">
          <span>
            <strong>BriefReady</strong> · Team StackUp (Shruti Mishra) · Final Round Build
          </span>
          <span>No claim without a real quote · Zero hallucinated scope · Full provenance</span>
        </div>
      </footer>
    </div>
  );
}
