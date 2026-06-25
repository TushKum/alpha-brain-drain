import { useTerminal } from '../store'

/** Shown in the page body when the current ticker has no usable snapshot. */
export function PageFallback() {
  const { ticker, loading, notFound, error, companies, setTicker } = useTerminal()

  if (loading) {
    return (
      <div className="center-state">
        <div>
          <div className="spinner" />
          <div className="muted">Analyzing talent signals for {ticker}…</div>
        </div>
      </div>
    )
  }

  if (notFound) {
    return (
      <div className="center-state">
        <div style={{ maxWidth: 460 }}>
          <h2 className="display" style={{ fontSize: 22, margin: '0 0 8px' }}>No coverage for {ticker} yet</h2>
          <p className="muted" style={{ marginBottom: 18 }}>
            This company hasn't been ingested. Pick a tracked company below, or load it via the ingestion API.
          </p>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', justifyContent: 'center' }}>
            {companies.map((c) => (
              <button key={c.ticker} className="btn" onClick={() => setTicker(c.ticker)}>
                {c.ticker}
              </button>
            ))}
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="center-state">
      <div style={{ maxWidth: 460 }}>
        <div className="banner warn" style={{ marginBottom: 16 }}>{error ?? 'Data unavailable.'}</div>
        <button className="btn primary" onClick={() => setTicker(ticker)}>Retry</button>
      </div>
    </div>
  )
}
