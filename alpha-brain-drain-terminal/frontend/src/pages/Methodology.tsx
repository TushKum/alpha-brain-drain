import { Card } from '../components/widgets'

export function Methodology() {
  return (
    <div className="page">
      <div className="page-head">
        <div className="eyebrow">Methodology &amp; Data</div>
        <h1 className="page-title">How the score is built</h1>
        <p className="page-lede">A transparent, leading-indicator screen designed to prioritize diligence — every input and weight is shown.</p>
      </div>

      <div className="grid">
        <div className="c7">
          <Card title="Target Vulnerability Score (TVS)">
            <p style={{ marginTop: 0, color: 'var(--ink-2)' }}>
              A 0–100 index blending three signals, scaled by whether departures are accelerating:
            </p>
            <div style={{ background: 'var(--surface-2)', border: '1px solid var(--border)', borderRadius: 10, padding: '14px 16px', fontSize: 14 }}>
              <strong>TVS</strong> = ( 0.45·Attrition + 0.35·Sentiment + 0.20·Distress ) × Acceleration
            </div>
            <ul style={{ color: 'var(--ink-2)', lineHeight: 1.7, marginTop: 16 }}>
              <li><strong>Attrition (45%)</strong> — annualized senior-attrition rate, on a saturating curve.</li>
              <li><strong>Sentiment (35%)</strong> — mean employee-review sentiment (NLP, −1…+1).</li>
              <li><strong>Distress language (20%)</strong> — prevalence × severity of flight-risk terms.</li>
              <li><strong>Acceleration (×0.9–1.2)</strong> — whether exits are speeding up now.</li>
            </ul>
            <p style={{ color: 'var(--ink-2)' }}>
              Bands: <strong>Stable</strong> &lt;40 · <strong>Watch</strong> 40–59 · <strong>Elevated</strong> 60–79 · <strong>Critical</strong> ≥80.
            </p>
          </Card>
        </div>
        <div className="c5">
          <Card title="Valuation adjustment">
            <ul style={{ color: 'var(--ink-2)', lineHeight: 1.7, marginTop: 0 }}>
              <li>Gate: year-over-year attrition acceleration <strong>&gt; 15%</strong>.</li>
              <li>Haircut: <strong>5–15%</strong>, scaled by current attrition severity.</li>
              <li>Applied to the company's projected enterprise value.</li>
            </ul>
            <p style={{ color: 'var(--ink-2)' }}>The gate and band are <strong>tunable assumptions</strong>, not estimated coefficients.</p>
          </Card>

          <Card title="Inputs & limitations" className="" >
            <ul style={{ color: 'var(--ink-2)', lineHeight: 1.7, marginTop: 0 }}>
              <li>Inputs: executive departures, employee reviews (~180 / company), 12-month aggregates.</li>
              <li>Reviews are NLP-scored at ingest; analysis reads persisted data.</li>
              <li><strong>Leading indicator, not a causal claim</strong>; not investment advice.</li>
              <li className="muted"><strong>Demo data is illustrative and synthetic</strong>, flagged throughout. Production ingests licensed data via API.</li>
            </ul>
          </Card>
        </div>
      </div>
    </div>
  )
}
