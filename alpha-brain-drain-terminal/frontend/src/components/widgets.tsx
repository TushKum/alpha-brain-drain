import type { ReactNode } from 'react'
import { riskClass } from '../lib'

export function Card({
  title, sub, right, children, className = '',
}: { title?: string; sub?: string; right?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`card ${className}`}>
      {(title || right) && (
        <div className="card-head">
          <div>
            {title && <h3 className="card-title">{title}</h3>}
            {sub && <div className="card-sub">{sub}</div>}
          </div>
          {right}
        </div>
      )}
      {children}
    </section>
  )
}

export function RiskPill({ band }: { band: string }) {
  return (
    <span className={`pill ${riskClass(band)}`}>
      <span className="pdot" />
      {band}
    </span>
  )
}

export function Kpi({
  label, value, foot, tone,
}: { label: string; value: ReactNode; foot?: ReactNode; tone?: 'up' | 'down' }) {
  return (
    <div className="kpi">
      <div className="k">{label}</div>
      <div className={`v sm num ${tone ?? ''}`}>{value}</div>
      {foot && <div className="foot">{foot}</div>}
    </div>
  )
}

export function DemoBadge() {
  return (
    <span className="synthetic-note" title="Illustrative synthetic data — not a live feed.">
      ● Illustrative demo data
    </span>
  )
}

export function EmptyChart({ message }: { message: string }) {
  return (
    <div style={{ minHeight: 180, display: 'grid', placeItems: 'center', color: 'var(--ink-3)', fontSize: 13 }}>
      {message}
    </div>
  )
}
