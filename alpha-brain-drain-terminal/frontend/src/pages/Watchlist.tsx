import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useTerminal } from '../store'
import { Card, RiskPill } from '../components/widgets'
import { fetchAnalyze, type CompanyOut } from '../api'
import { pct, usd } from '../lib'

interface Row extends CompanyOut {
  tvs?: number
  band?: string
  attrition?: number
}

export function Watchlist() {
  const { companies, setTicker } = useTerminal()
  const navigate = useNavigate()
  const [rows, setRows] = useState<Row[]>([])

  useEffect(() => {
    let alive = true
    setRows(companies.map((c) => ({ ...c })))
    Promise.all(
      companies.map(async (c): Promise<Row> => {
        try {
          const a = await fetchAnalyze(c.ticker)
          return { ...c, tvs: a.score.tvs, band: a.score.risk_band, attrition: a.attrition.annualized_attrition_rate }
        } catch {
          return { ...c }
        }
      }),
    ).then((res) => {
      if (!alive) return
      res.sort((x, y) => (y.tvs ?? -1) - (x.tvs ?? -1))
      setRows(res)
    })
    return () => { alive = false }
  }, [companies])

  const open = (t: string) => { setTicker(t); navigate('/') }

  return (
    <div className="page">
      <div className="page-head">
        <div className="eyebrow">Portfolio Watchlist</div>
        <h1 className="page-title">Tracked companies, ranked by risk</h1>
        <p className="page-lede">The model discriminates: companies range from stable to critical. Select any target to open its full assessment.</p>
      </div>

      <Card className="flush">
        <table className="tbl">
          <thead>
            <tr><th>Company</th><th>TVS</th><th>Risk</th><th>Ann. attrition</th><th>Projected EV</th><th>Reviews</th></tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.ticker} className="clickable" onClick={() => open(r.ticker)}>
                <td>
                  <div style={{ fontWeight: 600 }}>{r.ticker}</div>
                  <div className="muted" style={{ fontSize: 12 }}>{r.name}</div>
                </td>
                <td className="num" style={{ fontWeight: 600, fontSize: 16 }}>{r.tvs != null ? r.tvs.toFixed(1) : '…'}</td>
                <td>{r.band ? <RiskPill band={r.band} /> : <span className="muted">—</span>}</td>
                <td className="num">{r.attrition != null ? pct(r.attrition, 0) : '—'}</td>
                <td className="num muted">{usd(r.projected_valuation_usd)}</td>
                <td className="num muted">{r.reviews_count}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  )
}
