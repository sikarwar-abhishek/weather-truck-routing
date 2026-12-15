import { useEffect, useState } from 'react'

// The backend is one request, so these stages are paced by time, not by real progress.
const STAGES = ['Finding route alternatives…', 'Creating weather checkpoints…', 'Loading forecasts…', 'Calculating route safety…']

export function LoadingStages() {
  const [i, setI] = useState(0)
  useEffect(() => {
    const t = setInterval(() => setI((n) => Math.min(n + 1, STAGES.length - 1)), 2500)
    return () => clearInterval(t)
  }, [])
  return <p className="panel status" role="status" aria-live="polite">{STAGES[i]}</p>
}
