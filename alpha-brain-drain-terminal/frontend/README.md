# Brain-Drain Terminal — Frontend (The War Room)

A dark-mode, high-end "war room" dashboard for the Alpha Brain-Drain Terminal.
Built with **Vite + React + TypeScript + Framer Motion** and **hand-crafted SVG
charts** (no chart library — every gradient and path is bespoke for the
sculpted-metallic aesthetic).

## Design language
- **Dark, matte, architectural.** Layered radial gradients + film-grain noise.
- **Gold = authority, Crimson = danger.** Metallic gradient fills (`background-clip: text`).
- **Conclusion first.** The Target Vulnerability Score (gauge) leads; the data justifies it.

## The narrative panels
| Panel | Source | The story it tells |
| ----- | ------ | ------------------ |
| **TVS Hero** | `/analyze` `score` | Animated gauge + count-up. Crimson when CRITICAL, gold otherwise. |
| **Predictive Valuation Impact** | `/historical` `valuation_impact` | Projected → risk-adjusted EV with the brain-drain haircut. |
| **Sentiment Velocity** | `/historical` `history` | The "sinking ship" — line dips below the waterline into red. |
| **Attrition Acceleration** | `/historical` `history` | Hockey-stick attrition with exec departures mapped as bars. |
| **Cultural Sentiment Network** | `/analyze` `sentiment` | Constellation of distress keywords, linked by failure type. |
| **Exodus Ledger** | `/analyze` `attrition.departures` | Named Director/VP+ exits, destinations, regretted flags. |

## Run

```bash
# 1. Backend must be live on :8000 (from the project root):
uvicorn app.main:app --reload --app-dir . --port 8000   # or via preview_start

# 2. Frontend:
cd frontend
npm install
npm run dev        # → http://localhost:5180
```

The Vite dev server **proxies `/api` → `http://127.0.0.1:8000`** (see
`vite.config.ts`), so the browser sees a single origin — no CORS. Change the
target there if the backend moves.

```bash
npm run build      # tsc --noEmit + production bundle into dist/
npm run typecheck  # types only
```

Opens on ticker **`ADD`** (a CRITICAL target). Type any ticker + **ANALYZE** to
re-run; the same ticker always yields the same data (the backend is ticker-seeded).
