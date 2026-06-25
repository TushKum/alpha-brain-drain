import { Route, Routes } from 'react-router-dom'
import { Shell } from './components/Shell'
import { Overview } from './pages/Overview'
import { Attrition } from './pages/Attrition'
import { Sentiment } from './pages/Sentiment'
import { Valuation } from './pages/Valuation'
import { Methodology } from './pages/Methodology'
import { Watchlist } from './pages/Watchlist'

export function App() {
  return (
    <Routes>
      <Route element={<Shell />}>
        <Route index element={<Overview />} />
        <Route path="attrition" element={<Attrition />} />
        <Route path="sentiment" element={<Sentiment />} />
        <Route path="valuation" element={<Valuation />} />
        <Route path="methodology" element={<Methodology />} />
        <Route path="watchlist" element={<Watchlist />} />
        <Route path="*" element={<Overview />} />
      </Route>
    </Routes>
  )
}
