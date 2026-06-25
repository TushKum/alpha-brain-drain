import { useTerminal } from '../store'
import { Card, Kpi, RiskPill } from '../components/widgets'
import { ScoreBar, SubscoreBars } from '../components/charts'
import { PageFallback } from '../components/states'
import { PEER_ATTRITION_MEDIAN, pct, recommendationFor, signedPct, usd } from '../lib'

export function Overview() {
  const { analyze, historical, companies, ticker } = useTerminal()
  if (!analyze) return <PageFallback />

  const s = analyze.score
  const vi = historical?.valuation_impact
  const name = companies.find((c) => c.ticker === ticker)?.name ?? analyze.company_ticker
  const aboveMedian = analyze.attrition.annualized_attrition_rate > PEER_ATTRITION_MEDIAN

  return (
    <div className="page">
      <div className="page-head">
        <div className="eyebrow">Executive Summary</div>
        <h1 className="page-title">{name} <span className="muted" style={{ fontWeight: 400 }}>· {analyze.company_ticker}</span></h1>
      </div>

      {/* Conclusion-first verdict */}
      <div className="grid" style={{ marginBottom: 20 }}>
        <div className="c7">
          <Card>
            <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 14 }}>
              <RiskPill band={s.risk_band} />
              <span className="eyebrow">90-day talent risk assessment</span>
            </div>
            <h2 className="display" style={{ fontSize: 24, lineHeight: 1.3, margin: '0 0 14px' }}>
              {s.headline}
            </h2>
            <div className="banner info" style={{ background: 'var(--surface-2)', border: '1px solid var(--border)', color: 'var(--ink-2)' }}>
              <strong style={{ color: 'var(--ink)' }}>Recommendation. </strong>
              {recommendationFor(s.risk_band)}
            </div>
          </Card>
        </div>

        <div className="c5">
          <Card className="">
            <div className="eyebrow" style={{ marginBottom: 10 }}>Estimated enterprise value at risk</div>
            {vi ? (
              <>
                <div className="display num" style={{ fontSize: 44, lineHeight: 1, color: vi.is_high_risk ? 'var(--critical)' : 'var(--ink)' }}>
                  {vi.is_high_risk ? usd(vi.valuation_discount_usd) : '— '}
                </div>
                <div className="muted" style={{ marginTop: 10, fontSize: 13.5 }}>
                  {vi.is_high_risk
                    ? <>a <strong>{vi.discount_pct.toFixed(1)}%</strong> illustrative haircut on {usd(vi.projected_valuation_usd)} projected EV</>
                    : <>below the risk threshold — no valuation adjustment indicated (projected EV {usd(vi.projected_valuation_usd)})</>}
                </div>
              </>
            ) : (
              <div className="muted">12-month history unavailable for this company.</div>
            )}
          </Card>
        </div>
      </div>

      {/* Supporting score + metrics */}
      <div className="grid">
        <div className="c7">
          <Card title="Target Vulnerability Score (TVS)" sub="0 = stable · 100 = severe brain-drain risk · ≥ 80 is critical">
            <ScoreBar score={s} />
            <div style={{ marginTop: 22 }}>
              <div className="eyebrow" style={{ marginBottom: 12 }}>Score drivers</div>
              <SubscoreBars score={s} />
            </div>
          </Card>
        </div>
        <div className="c5">
          <Card title="Key indicators">
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 22 }}>
              <Kpi label="Annualized senior attrition" value={pct(analyze.attrition.annualized_attrition_rate, 0)} tone={aboveMedian ? 'up' : undefined} foot={`sector median ~${pct(PEER_ATTRITION_MEDIAN, 0)}`} />
              <Kpi label="Sentiment velocity" value={signedPct(historical?.sentiment_velocity.percent_change ?? null)} foot={historical?.sentiment_velocity.trend ?? '—'} />
              <Kpi label="Distress mentions" value={pct(analyze.sentiment.distress_mention_share, 0)} foot="of reviews" />
              <Kpi label="Senior exits (90d)" value={analyze.attrition.departures_in_window} foot={`${analyze.attrition.departures_last_30d} in last 30d`} />
            </div>
          </Card>
        </div>
      </div>

      <p className="muted" style={{ fontSize: 12, marginTop: 22 }}>
        Illustrative synthetic demo data. Leading-indicator model; not a causal claim or investment advice. See Methodology.
      </p>
    </div>
  )
}
