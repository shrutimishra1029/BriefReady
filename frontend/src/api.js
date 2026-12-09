const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '');

async function fetchWithColdStartRetry(url, options = {}, retries = 2) {
  let lastError;
  for (let attempt = 0; attempt <= retries; attempt += 1) {
    try {
      const res = await fetch(url, options);
      // Render free tier can return 502/503 briefly while waking up
      if ((res.status === 502 || res.status === 503) && attempt < retries) {
        await new Promise((r) => setTimeout(r, 2500));
        continue;
      }
      return res;
    } catch (err) {
      lastError = err;
      if (attempt < retries) {
        await new Promise((r) => setTimeout(r, 2000));
        continue;
      }
    }
  }
  throw lastError || new Error('Unable to reach BriefReady API');
}

export async function fetchHealth() {
  const res = await fetchWithColdStartRetry(`${API_BASE}/api/health`, {}, 1);
  if (!res.ok) throw new Error('Unable to reach BriefReady API');
  return res.json();
}

export async function fetchSamples() {
  const res = await fetchWithColdStartRetry(`${API_BASE}/api/samples`, {}, 1);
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
    2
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
