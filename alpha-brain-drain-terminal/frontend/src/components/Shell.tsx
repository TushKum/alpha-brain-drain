import { NavLink, Outlet } from 'react-router-dom'
import { useTerminal } from '../store'

const TABS = [
  { to: '/', label: 'Overview', end: true },
  { to: '/attrition', label: 'Attrition' },
  { to: '/sentiment', label: 'Sentiment' },
  { to: '/valuation', label: 'Valuation' },
  { to: '/methodology', label: 'Methodology' },
  { to: '/watchlist', label: 'Watchlist' },
]

function Mark() {
  return (
    <svg className="brand-mark" viewBox="0 0 40 40" aria-hidden>
      <polygon points="20,3 35,11.5 35,28.5 20,37 5,28.5 5,11.5" fill="none" stroke="var(--green)" strokeWidth="2" />
      <path d="M14 27 L20 13 L26 27 M16.5 22 L23.5 22" fill="none" stroke="var(--green-deep)" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

export function Shell() {
  const { ticker, companies, setTicker, analyze, loading } = useTerminal()
  const current = companies.find((c) => c.ticker === ticker)

  return (
    <div className="app">
      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand">
            <Mark />
            <div>
              <div className="brand-name">Alpha <span className="accent">Talent Intelligence</span></div>
              <div className="brand-sub">Pre-deal talent diligence</div>
            </div>
          </div>

          <div className="topbar-spacer" />

          {(analyze?.is_synthetic ?? true) && (
            <span className="synthetic-note" title="Illustrative synthetic data — not a live feed.">
              ● Illustrative demo data
            </span>
          )}

          <div className="target-chip">
            <span className="label">Target</span>
            <span className="tk">{ticker}</span>
            <select value={ticker} onChange={(e) => setTicker(e.target.value)} aria-label="Select target company">
              {!current && <option value={ticker}>{ticker}</option>}
              {companies.map((c) => (
                <option key={c.ticker} value={c.ticker}>{c.ticker} — {c.name}</option>
              ))}
            </select>
          </div>
        </div>
      </header>

      <nav className="tabs">
        <div className="tabs-inner">
          {TABS.map((t) => (
            <NavLink key={t.to} to={t.to} end={t.end} className={({ isActive }) => `tab ${isActive ? 'active' : ''}`}>
              {t.label}
            </NavLink>
          ))}
        </div>
      </nav>

      {loading && (
        <div style={{ height: 2, background: 'var(--green)', opacity: 0.6, animation: 'spin 1s linear' }} />
      )}

      <Outlet />
    </div>
  )
}
