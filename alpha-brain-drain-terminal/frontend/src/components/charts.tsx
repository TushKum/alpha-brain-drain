import type {
  AttritionAcceleration,
  HistoricalResponse,
  MonthlyDataPoint,
  SentimentSummary,
  SentimentVelocity,
  TargetVulnerabilityScore,
} from '../api'
import { monthShort, pct, riskClass, sentiment2, signedPct, smoothPath, type Pt } from '../lib'
import { EmptyChart } from './widgets'

const RISK_FILL: Record<string, string> = {
  stable: 'var(--stable)',
  watch: 'var(--elevated)',
  elevated: 'var(--elevated)',
  critical: 'var(--critical)',
}

// --- TVS score bar (replaces the gauge) -------------------------------------
export function ScoreBar({ score }: { score: TargetVulnerabilityScore }) {
  const cls = riskClass(score.risk_band)
  const fill = RISK_FILL[cls]
  const tvs = Math.max(0, Math.min(100, score.tvs))
  return (
    <div>
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 12, marginBottom: 14 }}>
        <span className="display num" style={{ fontSize: 52, lineHeight: 1, color: 'var(--green-deep)' }}>
          {score.tvs.toFixed(1)}
        </span>
        <span className="muted" style={{ fontSize: 14 }}>/ 100 vulnerability index</span>
      </div>
      <div style={{ position: 'relative', height: 12, borderRadius: 6, background: 'var(--surface-2)', border: '1px solid var(--border)' }}>
        <div style={{ position: 'absolute', inset: 0, width: `${tvs}%`, background: fill, borderRadius: 6, transition: 'width .8s ease' }} />
        {/* critical threshold marker at 80 */}
        <div style={{ position: 'absolute', left: '80%', top: -4, bottom: -4, width: 2, background: 'var(--critical)', opacity: 0.7 }} />
      </div>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 7, fontSize: 11, color: 'var(--ink-3)' }}>
        <span>0 · stable</span>
        <span style={{ color: 'var(--critical)' }}>Critical ≥ 80</span>
        <span>100 · severe</span>
      </div>
    </div>
  )
}

export function SubscoreBars({ score }: { score: TargetVulnerabilityScore }) {
  const subs = [
    { label: 'Attrition', val: score.breakdown.attrition_subscore },
    { label: 'Sentiment', val: score.breakdown.sentiment_subscore },
    { label: 'Distress language', val: score.breakdown.distress_subscore },
  ]
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      {subs.map((s) => (
        <div key={s.label} style={{ display: 'grid', gridTemplateColumns: '130px 1fr 36px', alignItems: 'center', gap: 12 }}>
          <span style={{ fontSize: 12.5, color: 'var(--ink-2)' }}>{s.label}</span>
          <span style={{ height: 7, borderRadius: 4, background: 'var(--surface-2)', border: '1px solid var(--border)', overflow: 'hidden' }}>
            <span style={{ display: 'block', height: '100%', width: `${s.val}%`, background: s.val >= 65 ? 'var(--critical)' : 'var(--green)', borderRadius: 4 }} />
          </span>
          <span className="num" style={{ fontSize: 12.5, color: 'var(--ink-3)', textAlign: 'right' }}>{s.val.toFixed(0)}</span>
        </div>
      ))}
    </div>
  )
}

// --- Shared chart geometry --------------------------------------------------
const W = 640
const H = 240
const PAD = { l: 34, r: 16, t: 16, b: 26 }

function scaleX(i: number, n: number) {
  return PAD.l + (i / Math.max(1, n - 1)) * (W - PAD.l - PAD.r)
}

// --- Sentiment 12-month trend -----------------------------------------------
export function SentimentTrendChart({ history, velocity }: { history: MonthlyDataPoint[]; velocity: SentimentVelocity }) {
  if (history.length < 2) return <EmptyChart message="Not enough history to chart sentiment." />
  const n = history.length
  const vals = history.map((d) => d.average_sentiment_score)
  const yMax = Math.max(0.5, ...vals) + 0.08
  const yMin = Math.min(-0.5, ...vals) - 0.08
  const plotH = H - PAD.t - PAD.b
  const sy = (v: number) => PAD.t + (1 - (v - yMin) / (yMax - yMin)) * plotH
  const yZero = sy(0)
  const pts: Pt[] = history.map((d, i) => ({ x: scaleX(i, n), y: sy(d.average_sentiment_score) }))

  const color =
    velocity.trend === 'improving' ? 'var(--green)' : velocity.trend === 'deteriorating' ? 'var(--critical)' : 'var(--ink-3)'

  return (
    <div>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" style={{ minHeight: 200 }} preserveAspectRatio="xMidYMid meet">
        {[yMax, 0, yMin].map((v, i) => (
          <g key={i}>
            <line x1={PAD.l} y1={sy(v)} x2={W - PAD.r} y2={sy(v)} stroke={v === 0 ? '#d7ddd2' : 'var(--grid)'} strokeWidth="1" strokeDasharray={v === 0 ? '4 4' : ''} />
            <text x={PAD.l - 6} y={sy(v) + 3} textAnchor="end" className="axis-label">{sentiment2(v)}</text>
          </g>
        ))}
        <text x={W - PAD.r} y={yZero - 6} textAnchor="end" className="axis-label">Neutral</text>
        <path d={smoothPath(pts)} fill="none" stroke={color} strokeWidth="2.25" strokeLinecap="round" />
        {pts.map((p, i) => (
          <circle key={i} cx={p.x} cy={p.y} r={i === n - 1 ? 4 : 2.4} fill={color} stroke="#fff" strokeWidth="1.5" />
        ))}
        {history.map((d, i) => (
          <text key={i} x={scaleX(i, n)} y={H - 8} textAnchor="middle" className="axis-label">{monthShort(d.month_timestamp)}</text>
        ))}
      </svg>
      <div className="legend">
        <span className="legend-item">Q1 avg {sentiment2(velocity.first_quarter_avg)} → latest Q {sentiment2(velocity.last_quarter_avg)}</span>
        <span className="legend-item" style={{ color }}>{signedPct(velocity.percent_change)} · {velocity.trend}</span>
      </div>
    </div>
  )
}

// --- Attrition 12-month trend + departures ----------------------------------
export function AttritionTrendChart({ history, accel }: { history: MonthlyDataPoint[]; accel: AttritionAcceleration }) {
  if (history.length < 2) return <EmptyChart message="Not enough history to chart attrition." />
  const n = history.length
  const maxRate = Math.max(0.05, ...history.map((d) => d.key_developer_attrition_rate)) * 1.18
  const maxDep = Math.max(1, ...history.map((d) => d.executive_departures))
  const plotH = H - PAD.t - PAD.b
  const baseline = PAD.t + plotH
  const syRate = (v: number) => PAD.t + (1 - v / maxRate) * plotH
  const pts: Pt[] = history.map((d, i) => ({ x: scaleX(i, n), y: syRate(d.key_developer_attrition_rate) }))
  const barW = Math.min(18, ((W - PAD.l - PAD.r) / n) * 0.5)
  const color = accel.is_accelerating ? 'var(--critical)' : 'var(--green)'

  return (
    <div>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" style={{ minHeight: 200 }} preserveAspectRatio="xMidYMid meet">
        {[0.25, 0.5, 0.75, 1].map((g) => (
          <g key={g}>
            <line x1={PAD.l} y1={PAD.t + g * plotH} x2={W - PAD.r} y2={PAD.t + g * plotH} stroke="var(--grid)" strokeWidth="1" />
            <text x={PAD.l - 6} y={PAD.t + g * plotH + 3} textAnchor="end" className="axis-label">{pct(maxRate * (1 - g), 0)}</text>
          </g>
        ))}
        {history.map((d, i) => {
          const hb = (d.executive_departures / maxDep) * plotH * 0.55
          return <rect key={i} x={scaleX(i, n) - barW / 2} y={baseline - hb} width={barW} height={hb} rx={2} fill="#c9d2c8" opacity={0.7} />
        })}
        <path d={smoothPath(pts)} fill="none" stroke={color} strokeWidth="2.25" strokeLinecap="round" />
        {pts.map((p, i) => (
          <circle key={i} cx={p.x} cy={p.y} r={i === n - 1 ? 4 : 2.4} fill={color} stroke="#fff" strokeWidth="1.5" />
        ))}
        {history.map((d, i) => (
          <text key={i} x={scaleX(i, n)} y={H - 8} textAnchor="middle" className="axis-label">{monthShort(d.month_timestamp)}</text>
        ))}
      </svg>
      <div className="legend">
        <span className="legend-item"><span className="legend-swatch" style={{ background: color }} /> Key-dev attrition rate</span>
        <span className="legend-item"><span className="legend-swatch" style={{ background: '#c9d2c8' }} /> Exec departures / mo</span>
        <span className="legend-item" style={{ color }}>{signedPct(accel.percent_change)} vs. 6 months ago</span>
      </div>
    </div>
  )
}

// --- Distress themes (replaces the constellation) ---------------------------
const CATEGORY: Record<string, string> = {
  restructuring: 'Org instability', reorg: 'Org instability', reorganization: 'Org instability', 're-org': 'Org instability',
  layoff: 'Org instability', layoffs: 'Org instability', rif: 'Org instability', downsizing: 'Org instability',
  'hiring freeze': 'Org instability', 'budget cut': 'Org instability', 'budget cuts': 'Org instability',
  burnout: 'Burnout', 'burned out': 'Burnout', 'burnt out': 'Burnout', overworked: 'Burnout', underpaid: 'Burnout',
  exhausted: 'Burnout', 'work-life balance': 'Burnout', 'long hours': 'Burnout',
  stagnant: 'Stagnation', 'no growth': 'Stagnation', 'no career growth': 'Stagnation', 'dead end': 'Stagnation',
  'no promotion': 'Stagnation', 'passed over': 'Stagnation',
  exodus: 'Talent flight', 'people are leaving': 'Talent flight', 'mass departure': 'Talent flight',
  'brain drain': 'Talent flight', attrition: 'Talent flight',
  toxic: 'Leadership', micromanage: 'Leadership', micromanagement: 'Leadership', 'low morale': 'Leadership',
  'checked out': 'Leadership', 'stock is tanking': 'Leadership', 'lost the plot': 'Leadership',
  'no vision': 'Leadership', 'leadership turnover': 'Leadership',
}
const catOf = (w: string) => CATEGORY[w] ?? 'Other'

export function DistressThemes({ sentiment }: { sentiment: SentimentSummary }) {
  const kws = sentiment.top_distress_keywords.slice(0, 8)
  if (!kws.length) {
    return <EmptyChart message="No notable distress language detected in reviews." />
  }
  const n = kws.length
  return (
    <div>
      {kws.map((k, i) => {
        const weight = (n - i) / n
        return (
          <div className="theme-row" key={k}>
            <span className="theme-name">{k}</span>
            <span className="theme-track">
              <span className="theme-fill" style={{ width: `${20 + weight * 80}%`, background: 'var(--critical)', opacity: 0.55 + weight * 0.35 }} />
            </span>
            <span className="theme-val">{catOf(k) === 'Other' ? '' : catOf(k)}</span>
          </div>
        )
      })}
      <div style={{ marginTop: 12 }}>
        <span className="muted" style={{ fontSize: 12.5 }}>
          {pct(sentiment.distress_mention_share, 0)} of reviews cite at least one flight-risk theme.
        </span>
      </div>
    </div>
  )
}
