const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '');
const RETRY_DELAYS_MS = [2000, 3000, 4000, 5000, 6000, 8000];
const REQUEST_TIMEOUT_MS = 25000;

async function fetchWithTimeout(url, options = {}, timeoutMs = REQUEST_TIMEOUT_MS) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetch(url, { ...options, signal: controller.signal });
  } finally {
    clearTimeout(timer);
  }
}

async function fetchWithColdStartRetry(url, options = {}, retries = 6) {
  let lastError;
  for (let attempt = 0; attempt <= retries; attempt += 1) {
    try {
      const res = await fetchWithTimeout(url, options);
      // Render free tier can return 502/503/504 briefly while waking from sleep
      if ((res.status === 502 || res.status === 503 || res.status === 504) && attempt < retries) {
        const delay = RETRY_DELAYS_MS[Math.min(attempt, RETRY_DELAYS_MS.length - 1)];
        await new Promise((r) => setTimeout(r, delay));
        continue;
      }
      return res;
    } catch (err) {
      lastError = err;
      if (attempt < retries) {
        const delay = RETRY_DELAYS_MS[Math.min(attempt, RETRY_DELAYS_MS.length - 1)];
        await new Promise((r) => setTimeout(r, delay));
        continue;
      }
    }
  }
  throw lastError || new Error('Unable to reach BriefReady API');
}

async function parseErrorDetail(res, fallbackMessage) {
  let detail = fallbackMessage;
  try {
    const err = await res.json();
    if (err?.detail) detail = typeof err.detail === 'string' ? err.detail : detail;
  } catch {
    // ignore JSON parse failure
  }
  return detail;
}

export async function fetchHealth() {
  const res = await fetchWithColdStartRetry(`${API_BASE}/api/health`, {}, 4);
  if (!res.ok) throw new Error('Unable to reach BriefReady API');
  return res.json();
}

export async function fetchSamples() {
  const res = await fetchWithColdStartRetry(`${API_BASE}/api/samples`, {}, 4);
  if (!res.ok) throw new Error('Unable to load sample messages');
  return res.json();
}

export async function fetchProfiles() {
  const res = await fetchWithColdStartRetry(`${API_BASE}/api/profiles`, {}, 4);
  if (!res.ok) throw new Error('Unable to load audit profiles');
  return res.json();
}

export async function reviewClientMessage(
  message,
  { forceOffline = false, profile = 'auto', messages = null } = {}
) {
  const body = {
    message: message || '',
    profile,
    force_offline: forceOffline,
  };
  if (Array.isArray(messages) && messages.length > 0) {
    body.messages = messages;
  }

  const res = await fetchWithColdStartRetry(
    `${API_BASE}/api/review`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    },
    6
  );
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res, 'Failed to review client message.'));
  }
  return res.json();
}

export async function ingestClientReply({
  originalText = '',
  messages = null,
  replyText,
  replySender = 'Client Reply',
  replyTimestamp = null,
  profile = 'auto',
  forceOffline = false,
  userEditedFields = {},
}) {
  const body = {
    original_text: originalText,
    reply_text: replyText,
    reply_sender: replySender,
    reply_timestamp: replyTimestamp,
    profile,
    force_offline: forceOffline,
    user_edited_fields: userEditedFields,
  };
  if (Array.isArray(messages) && messages.length > 0) {
    body.messages = messages;
  }

  const res = await fetchWithColdStartRetry(
    `${API_BASE}/api/review/reply`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    },
    6
  );
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res, 'Failed to re-ingest client reply.'));
  }
  return res.json();
}

export async function exportSignOffPdf(payload) {
  const res = await fetchWithColdStartRetry(
    `${API_BASE}/api/export/pdf`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    },
    4
  );
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res, 'Failed to generate Sign-Off PDF.'));
  }
  return res.blob();
}

export async function runLiveBenchmark() {
  const res = await fetchWithColdStartRetry(`${API_BASE}/api/benchmark`, {}, 4);
  if (!res.ok) {
    throw new Error(await parseErrorDetail(res, 'Failed to run benchmark suite.'));
  }
  return res.json();
}
