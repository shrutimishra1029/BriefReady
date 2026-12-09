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

export async function reviewClientMessage(message, forceOffline = false) {
  const res = await fetchWithColdStartRetry(
    `${API_BASE}/api/review`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message, force_offline: forceOffline }),
    },
    6
  );
  if (!res.ok) {
    let detail = 'Failed to review client message.';
    try {
      const err = await res.json();
      if (err?.detail) detail = typeof err.detail === 'string' ? err.detail : detail;
    } catch {
      // ignore JSON parse failure
    }
    throw new Error(detail);
  }
  return res.json();
}
