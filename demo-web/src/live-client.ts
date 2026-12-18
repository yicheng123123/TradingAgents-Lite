export type Retrieval = 'quality_v8' | 'fast_s3'
export type Status = 'QUEUED' | 'RUNNING' | 'CANCEL_REQUESTED' | 'SUCCEEDED' | 'FAILED' | 'CANCELLED'
export type LiveEvent = { task_id: string; seq: number; attempt: number; occurred_at: string; type: string; payload: Record<string, unknown> }
export type Task = { id: string; case_id: string; status: Status; attempt: number; config_id: string; created_at: string; retrieval_profile: Retrieval | null; error?: { code: string } | null }
export type Evidence = { rank?: number; id: string; document_id?: string; source_url?: string; page?: number | null }
export type Result = { decision: { action: string; rationale: string; evidence_ids: string[] }; citations: Evidence[]; usage: { charged_tokens: number; provider_attempts: number } }
export type Capability = {
  live_available: boolean
  cases?: { id: string; symbol: string; cutoff: string }[]
  retrieval_profiles: { id: Retrieval; recommended: boolean; ready: boolean; reason_code: string | null;
    reranker?: { model_name: string; adapter_version?: string | null; device: string } | null }[]
}
export const finished = (status: Status) => ['SUCCEEDED', 'FAILED', 'CANCELLED'].includes(status)

export class LiveError extends Error {
  constructor(public status: number, public code: string) {
    super(code)
  }
}

function apiBase() {
  const configured = (import.meta.env.VITE_LIVE_API_BASE as string | undefined)?.replace(/\/$/, '')
  return configured || '/api/v1'
}

async function fetchLive(path: string, bearer: string, options: RequestInit = {}) {
  const headers = new Headers(options.headers)
  if (bearer) headers.set('Authorization', 'Bearer ' + bearer)
  const response = await fetch(apiBase() + path, { ...options, headers, cache: 'no-store' })
  if (!response.ok) {
    const info = await response.json().catch(() => null)
    throw new LiveError(response.status, info?.error?.code ?? 'live_unavailable')
  }
  return response
}

export async function api<T>(path: string, bearer: string, options?: RequestInit): Promise<T> {
  const response = await fetchLive(path, bearer, options)
  if (!response.headers.get('content-type')?.includes('application/json')) {
    throw new LiveError(503, 'live_unavailable')
  }
  return await response.json() as T
}

export function parseEvent(frame: string): LiveEvent | null {
  const lines = frame.split(/\r?\n/).filter((line) => line.startsWith('data:'))
  if (!lines.length) return null
  return JSON.parse(lines.map((line) => line.slice(5).replace(/^ /, '')).join('\n')) as LiveEvent
}

export async function readEvents(id: string, bearer: string, last: number, signal: AbortSignal,
  onConnected: () => void, onEvent: (event: LiveEvent) => void) {
  const response = await fetchLive('/tasks/' + id + '/events', bearer, {
    headers: { Accept: 'text/event-stream', 'Last-Event-ID': String(last) }, signal,
  })
  if (!response.body || !response.headers.get('content-type')?.includes('text/event-stream')) {
    throw new LiveError(503, 'live_unavailable')
  }
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  try {
    onConnected()
    while (true) {
      const chunk = await reader.read()
      if (chunk.done) return
      buffer += decoder.decode(chunk.value, { stream: true })
      const messages = buffer.split(/\r?\n\r?\n/)
      buffer = messages.pop() ?? ''
      for (const frame of messages) {
        const event = parseEvent(frame)
        if (event && event.task_id === id) onEvent(event)
      }
    }
  } finally {
    void reader.cancel().catch(() => {})
    reader.releaseLock()
  }
}
