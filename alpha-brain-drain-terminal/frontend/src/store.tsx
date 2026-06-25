import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import {
  ApiError,
  fetchAnalyze,
  fetchCompanies,
  fetchHistorical,
  type AnalyzeResponse,
  type CompanyOut,
  type HistoricalResponse,
} from './api'

const DEFAULT_TICKER = 'MERI' // opens on a clear, high-risk example

interface TerminalState {
  ticker: string
  analyze: AnalyzeResponse | null
  historical: HistoricalResponse | null
  companies: CompanyOut[]
  loading: boolean
  notFound: boolean
  error: string | null
  setTicker: (t: string) => void
  reload: () => void
}

const Ctx = createContext<TerminalState | null>(null)

export function TerminalProvider({ children }: { children: ReactNode }) {
  const [ticker, setTickerState] = useState(DEFAULT_TICKER)
  const [analyze, setAnalyze] = useState<AnalyzeResponse | null>(null)
  const [historical, setHistorical] = useState<HistoricalResponse | null>(null)
  const [companies, setCompanies] = useState<CompanyOut[]>([])
  const [loading, setLoading] = useState(true)
  const [notFound, setNotFound] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const reqId = useRef(0)

  const load = useCallback(async (t: string) => {
    const id = ++reqId.current
    setLoading(true)
    setNotFound(false)
    setError(null)
    // Decouple the two fetches: a missing 12-month history must not blank the
    // whole terminal — the snapshot panels still render.
    const [aRes, hRes] = await Promise.allSettled([fetchAnalyze(t), fetchHistorical(t)])
    if (id !== reqId.current) return // stale response — a newer request superseded this

    if (aRes.status === 'fulfilled') {
      setAnalyze(aRes.value)
      setHistorical(hRes.status === 'fulfilled' ? hRes.value : null)
    } else {
      const err = aRes.reason
      if (err instanceof ApiError && err.status === 404) {
        setNotFound(true)
      } else {
        setError(err instanceof Error ? err.message : 'Data unavailable.')
      }
      setAnalyze(null)
      setHistorical(null)
    }
    setLoading(false)
  }, [])

  const setTicker = useCallback(
    (t: string) => {
      const v = t.trim().toUpperCase()
      if (!v) return
      setTickerState(v)
      void load(v)
    },
    [load],
  )

  const reload = useCallback(() => void load(ticker), [load, ticker])

  useEffect(() => {
    void load(DEFAULT_TICKER)
    fetchCompanies().then(setCompanies).catch(() => undefined)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return (
    <Ctx.Provider value={{ ticker, analyze, historical, companies, loading, notFound, error, setTicker, reload }}>
      {children}
    </Ctx.Provider>
  )
}

export function useTerminal(): TerminalState {
  const v = useContext(Ctx)
  if (!v) throw new Error('useTerminal must be used inside <TerminalProvider>')
  return v
}
