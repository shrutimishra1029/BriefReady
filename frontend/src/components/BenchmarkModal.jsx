import { useEffect, useRef, useState } from 'react';
import { runLiveBenchmark } from '../api';

const CATEGORY_LABELS = {
  all: 'All (20)',
  core_rules: 'Core 4 Rules',
  conflicts: 'Conflicts',
  reply_loop: 'Reply Loop',
  profiles: 'Profiles',
};

export default function BenchmarkModal({ open, onClose }) {
  const dialogRef = useRef(null);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [category, setCategory] = useState('all');

  async function executeSuite() {
    setLoading(true);
    setError('');
    try {
      const result = await runLiveBenchmark();
      setData(result);
    } catch (err) {
      setError(err.message || 'Could not run live benchmark.');
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    if (open) {
      if (!dialog.open) {
        dialog.showModal();
      }
      if (!data && !loading) {
        executeSuite();
      }
    } else if (dialog.open) {
      dialog.close();
    }
  }, [open]);

  // Light-dismiss fallback for browsers without native `closedby="any"` (Safari)
  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return undefined;

    const handleClose = () => {
      dialog.returnValue = '';
      onClose();
    };
    dialog.addEventListener('close', handleClose);

    if (!('closedBy' in HTMLDialogElement.prototype)) {
      const outside = (e) => {
        const r = dialog.getBoundingClientRect();
        return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
      };
      let pressedOutside = false;
      const onDown = (e) => {
        pressedOutside = outside(e);
      };
      const onUp = (e) => {
        if (pressedOutside && outside(e)) dialog.close();
      };
      dialog.addEventListener('pointerdown', onDown);
      dialog.addEventListener('pointerup', onUp);
      return () => {
        dialog.removeEventListener('close', handleClose);
        dialog.removeEventListener('pointerdown', onDown);
        dialog.removeEventListener('pointerup', onUp);
      };
    }

    return () => {
      dialog.removeEventListener('close', handleClose);
    };
  }, [onClose]);

  const visibleCases =
    data?.cases?.filter((c) => category === 'all' || c.category === category) || [];

  return (
    <dialog
      ref={dialogRef}
      className="benchmark-dialog"
      aria-labelledby="benchmark-dialog-title"
      {...{ closedby: 'any' }}
    >
      <div className="benchmark-dialog-inner">
        <header className="benchmark-dialog-header">
          <div>
            <h1 id="benchmark-dialog-title" className="benchmark-dialog-title">
              Live 20-Request Benchmark Harness
            </h1>
            <p className="benchmark-dialog-sub">
              Runs 20 messy real-world scenarios directly against the live Python verification, conflict, reply-closure, and profile engines.
            </p>
          </div>
          <div className="benchmark-header-actions">
            <button
              type="button"
              className="btn-primary-outline btn-compact"
              onClick={executeSuite}
              disabled={loading}
              autoFocus
            >
              {loading ? 'Running…' : 'Re-Run Suite'}
            </button>
            <form method="dialog">
              <button type="submit" className="btn-ghost btn-compact" aria-label="Close benchmark">
                Close
              </button>
            </form>
          </div>
        </header>

        {error && (
          <div className="error-banner" role="alert">
            {error}
          </div>
        )}

        {loading && !data && (
          <div className="benchmark-loading" role="status">
            Executing all 20 benchmark cases on the backend…
          </div>
        )}

        {data && (
          <>
            <div className="benchmark-score-strip">
              <div className="bench-stat bench-stat--pass">
                <span className="bench-stat-val">
                  {data.passed} / {data.total}
                </span>
                <span className="bench-stat-lbl">Passed ({data.pass_rate}%)</span>
              </div>
              <div className="bench-stat bench-stat--invariant">
                <span className="bench-stat-val">
                  {data.zero_unquoted_invariant ? '0 Violations' : 'Violation!'}
                </span>
                <span className="bench-stat-lbl">Zero-Unquoted Quote Invariant</span>
              </div>
              <div className="bench-stat">
                <span className="bench-stat-val">{data.total_duration_ms} ms</span>
                <span className="bench-stat-lbl">Total Runtime</span>
              </div>
            </div>

            <div className="filter-pills benchmark-filters" role="group" aria-label="Filter benchmark categories">
              {Object.entries(CATEGORY_LABELS).map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  className={`filter-pill ${category === key ? 'is-selected' : ''}`}
                  aria-pressed={category === key}
                  onClick={() => setCategory(key)}
                >
                  {label}
                </button>
              ))}
            </div>

            <div className="benchmark-list-wrap">
              <ul className="benchmark-list">
                {visibleCases.map((c) => (
                  <li
                    key={c.id}
                    className={`benchmark-row ${c.passed ? 'is-pass' : 'is-fail'}`}
                  >
                    <div className="benchmark-row-top">
                      <span className="benchmark-num">#{c.number}</span>
                      <span className="benchmark-title">{c.title}</span>
                      <span className="benchmark-cat-chip">{CATEGORY_LABELS[c.category] || c.category}</span>
                      <span className={`benchmark-badge ${c.passed ? 'benchmark-badge--pass' : 'benchmark-badge--fail'}`}>
                        {c.passed ? 'PASS' : 'FAIL'}
                      </span>
                    </div>
                    <p className="benchmark-summary">{c.summary}</p>
                    <div className="benchmark-meta">
                      <span>Check: {c.expected_check}</span>
                      <span className="benchmark-ms">{c.duration_ms} ms</span>
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          </>
        )}
      </div>
    </dialog>
  );
}
