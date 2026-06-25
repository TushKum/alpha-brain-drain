import { useTerminal } from '../store'
import { Card, Kpi } from '../components/widgets'
import { AttritionTrendChart } from '../components/charts'
import { EmptyChart } from '../components/widgets'
import { PageFallback } from '../components/states'
import { pct, signedPct } from '../lib'

export function Attrition() {
  const { analyze, historical } = useTerminal()
  if (!analyze) return <PageFallback />

  const at = analyze.attrition
  const exits = at.departures.slice(0, 10)

  return (
    <div className="page">
      <div className="page-head">
        <div className="eyebrow">Talent Attrition</div>
        <h1 className="page-title">Senior departures &amp; acceleration</h1>
        <p className="page-lede">How fast leadership is leaving, and whether the pace is rising versus six months ago.</p>
      </div>

      <div className="grid">
        <div className="c8">
          <Card title="12-month attrition trend" sub="Key-developer attrition rate with monthly executive departures">
            {historical ? <AttritionTrendChart history={historical.history} accel={historical.attrition_acceleration} />
              : <EmptyChart message="12-month history unavailable for this company." />}
          </Card>
        </div>
        <div className="c4">
          <Card title="Attrition indicators">
            <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
              <Kpi label="Annualized senior attrition" value={pct(at.annualized_attrition_rate, 0)} foot={`${at.departures_in_window} exits in ${at.window_days}d`} />
              <Kpi label="Acceleration vs. 6mo ago" value={signedPct(historical?.attrition_acceleration.percent_change ?? null)} foot={historical?.attrition_acceleration.is_accelerating ? 'accelerating' : 'steady / easing'} />
              <Kpi label="Regretted losses" value={pct(at.regretted_share, 0)} foot="of departures" />
              <Kpi label="Senior headcount" value={at.senior_headcount.toLocaleString()} foot="executive population" />
            </div>
          </Card>
        </div>
      </div>

      <Card title="Executive departures (90 days)" sub={`${at.departures_in_window} Director/VP+ exits in the rolling window`} className="" >
        {exits.length ? (
          <div style={{ overflowX: 'auto' }}>
            <table className="tbl">
              <thead>
                <tr><th>Name</th><th>Role</th><th>Tenure</th><th>Destination</th><th>When</th><th>Flag</th></tr>
              </thead>
              <tbody>
                {exits.map((e, i) => (
                  <tr key={i}>
                    <td style={{ fontWeight: 600 }}>{e.full_name}</td>
                    <td className="muted">{e.title}</td>
                    <td className="num">{e.tenure_years.toFixed(1)}y</td>
                    <td>{e.destination}</td>
                    <td className="num muted">{e.days_ago}d ago</td>
                    <td>{e.is_regretted && <span className="pill critical" style={{ fontSize: 9.5, padding: '2px 8px' }}>Regretted</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : <EmptyChart message="No senior departures in the current window." />}
      </Card>
    </div>
  )
}
