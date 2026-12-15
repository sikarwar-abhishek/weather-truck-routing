import type { AnalysisRequest, AnalysisResponse } from '../types/api'

const BASE = import.meta.env.VITE_API_BASE_URL ?? ''

export class ApiError extends Error {
  code: string
  details?: Record<string, string[]>
  constructor(code: string, message: string, details?: Record<string, string[]>) {
    super(message)
    this.code = code
    this.details = details
  }
}

export async function postAnalysis(req: AnalysisRequest, signal?: AbortSignal): Promise<AnalysisResponse> {
  let res: Response
  try {
    res = await fetch(`${BASE}/api/route-analyses/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(req),
      signal,
    })
  } catch (e) {
    if (e instanceof DOMException && e.name === 'AbortError') throw e
    throw new ApiError('NETWORK_ERROR', 'Could not reach the server. Check your connection and try again.')
  }
  const body = await res.json().catch(() => null)
  if (!res.ok) {
    const err = body?.error
    throw new ApiError(err?.code ?? 'UPSTREAM_SERVICE_ERROR', err?.message ?? 'Something went wrong.', err?.details)
  }
  return body as AnalysisResponse
}
