// =============================================================================
// Shared utilities: formatting, a count-up hook, and SVG geometry helpers.
// =============================================================================
import { useEffect, useRef, useState } from 'react'

// --- Formatting --------------------------------------------------------------
export const pct = (x: number, digits = 1) => `${(x * 100).toFixed(digits)}%`

export const signedPct = (x: number | null, digits = 0) =>
  x === null ? '—' : `${x > 0 ? '+' : ''}${x.toFixed(digits)}%`

export const sentiment2 = (x: number) => (x >= 0 ? '+' : '') + x.toFixed(2)

/** Compact USD: $7.82B / $940M. */
export function usd(value: number): string {
  if (value >= 1e9) return `$${(value / 1e9).toFixed(2)}B`
  if (value >= 1e6) return `$${(value / 1e6).toFixed(0)}M`
  return `$${value.toFixed(0)}`
}

export function usdPrecise(value: number): string {
  if (value >= 1e9) return `$${(value / 1e9).toFixed(3)}B`
  if (value >= 1e6) return `$${(value / 1e6).toFixed(1)}M`
  return `$${value.toLocaleString()}`
}

/** "2025-01" → "JAN". */
export function monthShort(stamp: string): string {
  const names = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC']
  const m = parseInt(stamp.split('-')[1] ?? '1', 10)
  return names[(m - 1) % 12] ?? stamp
}

// --- Animated count-up (spring-ish easing) -----------------------------------
export function useCountUp(target: number, durationMs = 1400, deps: unknown[] = []): number {
  const [value, setValue] = useState(0)
  const raf = useRef<number>()
  useEffect(() => {
    const start = performance.now()
    const from = 0
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / durationMs)
      // easeOutExpo — fast then settles, reads as "locking in"
      const eased = t === 1 ? 1 : 1 - Math.pow(2, -10 * t)
      setValue(from + (target - from) * eased)
      if (t < 1) raf.current = requestAnimationFrame(tick)
    }
    raf.current = requestAnimationFrame(tick)
    return () => {
      if (raf.current) cancelAnimationFrame(raf.current)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [target, durationMs, ...deps])
  return value
}

// --- Domain helpers ----------------------------------------------------------
/** CSS class suffix for a risk band/level (matches .pill / color tokens). */
export function riskClass(band: string): string {
  const b = band.toUpperCase()
  if (b === 'CRITICAL' || b === 'HIGH') return 'critical'
  if (b === 'ELEVATED') return 'elevated'
  if (b === 'WATCH') return 'watch'
  return 'stable'
}

/** One-line analyst recommendation mapped to the risk band. */
export function recommendationFor(band: string): string {
  switch (band.toUpperCase()) {
    case 'CRITICAL':
      return 'Diligence flag: model a retention/valuation adjustment before close, and verify management depth.'
    case 'ELEVATED':
      return 'Heightened watch: pressure-test retention plans and key-person dependencies in diligence.'
    case 'WATCH':
      return 'Monitor: early signs of talent erosion; no adjustment warranted on current signals.'
    default:
      return 'Stable: talent attrition is not a material risk on current signals.'
  }
}

// Sector reference points for context (illustrative benchmarks).
export const PEER_ATTRITION_MEDIAN = 0.09 // ~9% annualized senior attrition
export const PEER_SENTIMENT_MEDIAN = 0.12 // mildly positive

// --- Geometry ----------------------------------------------------------------
export const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, v))
export const lerp = (a: number, b: number, t: number) => a + (b - a) * t
export const invLerp = (a: number, b: number, v: number) => (b === a ? 0 : (v - a) / (b - a))

/** Map a value from one range to another, clamped. */
export function mapRange(v: number, inA: number, inB: number, outA: number, outB: number): number {
  return lerp(outA, outB, clamp(invLerp(inA, inB, v), 0, 1))
}

export interface Pt {
  x: number
  y: number
}

/** Smooth (Catmull-Rom → cubic Bézier) path through points, for sculpted curves. */
export function smoothPath(points: Pt[], tension = 0.5): string {
  if (points.length < 2) return ''
  if (points.length === 2) return `M ${points[0].x} ${points[0].y} L ${points[1].x} ${points[1].y}`
  let d = `M ${points[0].x} ${points[0].y}`
  for (let i = 0; i < points.length - 1; i++) {
    const p0 = points[i - 1] ?? points[i]
    const p1 = points[i]
    const p2 = points[i + 1]
    const p3 = points[i + 2] ?? p2
    const c1x = p1.x + ((p2.x - p0.x) / 6) * tension * 2
    const c1y = p1.y + ((p2.y - p0.y) / 6) * tension * 2
    const c2x = p2.x - ((p3.x - p1.x) / 6) * tension * 2
    const c2y = p2.y - ((p3.y - p1.y) / 6) * tension * 2
    d += ` C ${c1x.toFixed(2)} ${c1y.toFixed(2)}, ${c2x.toFixed(2)} ${c2y.toFixed(2)}, ${p2.x.toFixed(2)} ${p2.y.toFixed(2)}`
  }
  return d
}
