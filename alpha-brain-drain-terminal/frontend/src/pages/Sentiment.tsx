import { useTerminal } from '../store'
import { Card, EmptyChart, Kpi } from '../components/widgets'
import { DistressThemes, SentimentTrendChart } from '../components/charts'
import { PageFallback } from '../components/states'
import { pct, sentiment2, signedPct } from '../lib'

export function Sentiment() {
  const { analyze, historical } = useTerminal()
  if (!analyze) return <PageFallback />

  const sm = analyze.sentiment

  return (
    <div className="page">
      <div className="page-head">
        <div className="eyebrow">Employee Sentiment</div>
        <h1 className="page-title">Workforce sentiment &amp; distress themes</h1>
        <p className="page-lede">Twelve-month sentiment trajectory from employee reviews, scored by NLP, and the themes driving negative signal.</p>
      </div>

      <div className="grid" style={{ marginBottom: 20 }}>
        <div className="c8">
          <Card title="12-month sentiment trend" sub="Mean review sentiment, −1 (negative) to +1 (positive)">
            {historical ? <SentimentTrendChart history={historical.history} velocity={historical.sentiment_velocity} />
              : <EmptyChart message="12-month history unavailable for this company." />}
          </Card>
        </div>
        <div className="c4">
          <Card title="Sentiment indicators">
            <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
              <Kpi label="Mean sentiment" value={sentiment2(sm.average_sentiment)} foot={`${pct(sm.negative_share, 0)} negative reviews`} />
              <Kpi label="Velocity (Q4 vs Q1)" value={signedPct(historical?.sentiment_velocity.percent_change ?? null)} foot={historical?.sentiment_velocity.trend ?? '—'} />
              <Kpi label="Avg rating" value={`${sm.average_rating.toFixed(1)} / 5`} foot={`${sm.review_count} reviews`} />
              <Kpi label="Distress mentions" value={pct(sm.distress_mention_share, 0)} foot="of reviews" />
            </div>
          </Card>
        </div>
      </div>

      <Card title="Distress theme map" sub="Most-cited flight-risk themes across reviews (ranked)">
        <DistressThemes sentiment={sm} />
      </Card>
    </div>
  )
}
