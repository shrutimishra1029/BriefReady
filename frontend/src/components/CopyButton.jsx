import { useRef, useState } from 'react';

let lastAnnouncement = '';

function legacyCopy(text) {
  const previousFocus = document.activeElement;
  const field = Object.assign(document.createElement('textarea'), { value: text });
  field.setAttribute('readonly', '');
  field.style.cssText = 'position:fixed;inset-block-start:0;opacity:0';
  document.body.append(field);
  field.select();
  try {
    return document.execCommand('copy');
  } finally {
    field.remove();
    previousFocus?.focus?.({ preventScroll: true });
  }
}

export default function CopyButton({ getText, label = 'Copy', className = '' }) {
  const [status, setStatus] = useState('idle'); // idle | copied | failed
  const [liveMessage, setLiveMessage] = useState('');
  const timerRef = useRef(null);

  async function handleCopy() {
    const text = typeof getText === 'function' ? getText() : '';
    if (!text) return;

    let ok = false;
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(text);
        ok = true;
      } else {
        ok = legacyCopy(text);
      }
    } catch {
      ok = legacyCopy(text);
    }

    clearTimeout(timerRef.current);
    setStatus(ok ? 'copied' : 'failed');

    let message = ok ? 'Copied' : 'Copy failed';
    if (message === lastAnnouncement) {
      message += '\u00A0';
    }
    lastAnnouncement = message;
    setLiveMessage(message);

    timerRef.current = setTimeout(() => {
      setStatus('idle');
      setLiveMessage('');
    }, 2200);
  }

  return (
    <span className="copy-control">
      <button
        type="button"
        className={`btn-copy ${className}`.trim()}
        data-copied={status === 'copied' ? '' : undefined}
        data-failed={status === 'failed' ? '' : undefined}
        onClick={handleCopy}
      >
        <span className="btn-copy-icon" aria-hidden="true">
          {status === 'copied' ? (
            <svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="2.2">
              <path d="M4.5 10.5l3.5 3.5 7.5-8" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          ) : (
            <svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.8">
              <rect x="7" y="7" width="9" height="10" rx="1.8" />
              <path d="M13 7V5a1.8 1.8 0 0 0-1.8-1.8H5.8A1.8 1.8 0 0 0 4 5v7.2A1.8 1.8 0 0 0 5.8 14H7" />
            </svg>
          )}
        </span>
        <span>{status === 'copied' ? 'Copied!' : status === 'failed' ? 'Copy failed' : label}</span>
      </button>
      <span className={`copy-status-tip ${liveMessage ? 'is-visible' : ''}`} role="status">
        {liveMessage}
      </span>
    </span>
  );
}
