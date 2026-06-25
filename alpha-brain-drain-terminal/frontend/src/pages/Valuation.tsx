import { useTerminal } from '../store'
import { Card, Kpi, RiskPill } from '../components/widgets'
import { PageFallback } from '../components/states'
import { signedPct, usd, usdPrecise } from '../lib'

export function Valuation() {
  const { analyze, historical } = useTerminal()
  if (!analyze) return <PageFallback />

  if (!historical) {
    return (
      <div className="page">
        <div className="page-head"><div className="eyebrow">Valuation Impact</div><h1 className="page-title">Valuation impact</h1></div>
        <Card><div className="muted">12-month history is required for the valuation model and is unavailable for this company.</div></Card>
      </div>
    )
  }

  const vi = historical.valuation_impact

  return (
    <div className="page">
      <div className="page-head">
        <div className="eyebrow">Valuation Impact</div>
        <h1 className="page-title">Illustrative valuation adjustment</h1>
        <p className="page-lede">A scenario haircut applied when year-over-year attrition acceleration breaches the 15% gate. Figures are illustrative, not a forecast.</p>
      </div>

      <div className="grid" style={{ marginBottom: 20 }}>
        <div className="c8">
          <Card title="Projected vs. risk-adjusted enterprise value" right={<RiskPill band={vi.risk_level} />}>
            <div style={{ display: 'flex', alignItems: 'flex-end', gap: 28, flexWrap: 'wrap' }}>
              <div>
                <div className="eyebrow">Projected EV</div>
                <div className="display num" style={{ fontSize: 34, color: 'var(--ink-2)', textDecoration: vi.is_high_risk ? 'line-through' : 'none', textDecorationColor: 'var(--critical)' }}>
                  {usd(vi.projected_valuation_usd)}
                </div>
              </div>
              {vi.is_high_risk && (
                <>
                  <div style={{ color: 'var(--ink-3)', fontSize: 22, paddingBottom: 6 }}>→</div>
                  <div>
                    <div className="eyebrow">Risk-adjusted EV</div>
                    <div className="display num" style={{ fontSize: 34, color: 'var(--green-deep)' }}>{usd(vi.adjusted_valuation_usd)}</div>
                  </div>
                  <div style={{ marginLeft: 'auto', textAlign: 'right' }}>
                    <div className="eyebrow">Illustrative haircut</div>
                    <div className="display num" style={{ fontSize: 30, color: 'var(--critical)' }}>−{vi.discount_pct.toFixed(1)}%</div>
                    <div className="muted num" style={{ fontSize: 13 }}>−{usdPrecise(vi.valuation_discount_usd)}</div>
                  </div>
                </>
              )}
            </div>
            <div className="banner" style={{ marginTop: 20, background: 'var(--surface-2)', border: '1px solid var(--border)', color: 'var(--ink-2)' }}>
              {vi.rationale}
            </div>
          </Card>
        </div>
        <div className="c4">
          <Card title="Model inputs">
            <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
              <Kpi label="YoY attrition acceleration" value={signedPct(vi.yoy_attrition_acceleration_pct)} tone={vi.is_high_risk ? 'up' : undefined} />
              <Kpi label="High-risk gate" value="> 15%" foot="triggers an adjustment" />
              <Kpi label="Haircut band" value="5% – 15%" foot="scaled by current attrition severity" />
            </div>
          </Card>
        </div>
      </div>

      <p className="muted" style={{ fontSize: 12 }}>
        The gate (15%) and the 5–15% haircut band are <strong>tunable scenario assumptions</strong>, not estimated coefficients. This is a leading-indicator screen to prioritize diligence, not a valuation opinion.
      </p>
    </div>
  )
}
