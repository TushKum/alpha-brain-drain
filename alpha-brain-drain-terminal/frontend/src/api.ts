// =============================================================================
// API layer — types + fetch helpers. The Vite dev server proxies /api → :8000.
// =============================================================================

const BASE = '/api/v1'

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

// --- Snapshot ----------------------------------------------------------------
export interface TVSBreakdown {
  attrition_subscore: number
  sentiment_subscore: number
  distress_subscore: number
  acceleration_multiplier: number
  weights: { attrition: number; sentiment: number; distress: number }
}
export interface TargetVulnerabilityScore {
  tvs: number
  risk_band: 'STABLE' | 'WATCH' | 'ELEVATED' | 'CRITICAL'
  is_critical: boolean
  headline: string
  breakdown: TVSBreakdown
}
export interface ExecutiveDeparture {
  full_name: string
  title: string
  seniority: string
  department: string
  departure_date: string
  days_ago: number
  tenure_years: number
  is_regretted: boolean
  destination: string
}
export interface AttritionSummary {
  window_days: number
  senior_headcount: number
  departures_in_window: number
  departures_last_30d: number
  attrition_rate_window: number
  annualized_attrition_rate: number
  regretted_share: number
  departures: ExecutiveDeparture[]
}
export interface SentimentSummary {
  review_count: number
  average_sentiment: number
  average_rating: number
  negative_share: number
  distress_mention_share: number
  top_distress_keywords: string[]
}
export interface AnalyzeResponse {
  company_ticker: string
  analysis_timestamp: string
  window_days: number
  is_synthetic: boolean
  score: TargetVulnerabilityScore
  attrition: AttritionSummary
  sentiment: SentimentSummary
}

// --- Historical --------------------------------------------------------------
export interface MonthlyDataPoint {
  month_timestamp: string
  executive_departures: number
  key_developer_attrition_rate: number
  average_sentiment_score: number
}
export interface SentimentVelocity {
  first_quarter_avg: number
  last_quarter_avg: number
  absolute_change: number
  percent_change: number | null
  trend: 'improving' | 'stable' | 'deteriorating'
}
export interface AttritionAcceleration {
  recent_quarter_avg: number
  six_months_ago_avg: number
  absolute_change: number
  percent_change: number | null
  is_accelerating: boolean
  exec_departures_recent: number
  exec_departures_six_months_ago: number
}
export interface PredictiveValuationImpact {
  yoy_attrition_acceleration_pct: number | null
  is_high_risk: boolean
  risk_level: 'STABLE' | 'ELEVATED' | 'HIGH'
  projected_valuation_usd: number
  discount_pct: number
  valuation_discount_usd: number
  adjusted_valuation_usd: number
  rationale: string
}
export interface HistoricalResponse {
  company_ticker: string
  generated_at: string
  is_synthetic: boolean
  period_start: string
  period_end: string
  history: MonthlyDataPoint[]
  sentiment_velocity: SentimentVelocity
  attrition_acceleration: AttritionAcceleration
  valuation_impact: PredictiveValuationImpact
}

// --- Companies ---------------------------------------------------------------
export interface CompanyOut {
  ticker: string
  name: string
  senior_headcount: number
  projected_valuation_usd: number
  is_synthetic: boolean
  departures_count: number
  reviews_count: number
  monthly_points_count: number
}

async function getJSON<T>(url: string): Promise<T> {
  let res: Response
  try {
    res = await fetch(url, { headers: { Accept: 'application/json' } })
  } catch {
    throw new ApiError(0, 'Backend unreachable. Is the API running on :8000?')
  }
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`
    try {
      const body = await res.json()
      if (body?.detail) detail = body.detail
    } catch {
      /* keep status line */
    }
    throw new ApiError(res.status, detail)
  }
  return res.json() as Promise<T>
}

const enc = (t: string) => encodeURIComponent(t.trim().toUpperCase())

export const fetchAnalyze = (t: string) => getJSON<AnalyzeResponse>(`${BASE}/analyze/${enc(t)}`)
export const fetchHistorical = (t: string) => getJSON<HistoricalResponse>(`${BASE}/historical/${enc(t)}`)
export const fetchCompanies = () => getJSON<CompanyOut[]>(`${BASE}/companies`)
