import type {
  FactoryRunState,
  ProviderInfo,
  RegressionReport,
  RequirementsSpec,
  RunSummary,
  RuntimeChatResponse,
  SystemStatus,
} from '../types/forgeai'

const rawApiBase = (import.meta.env.VITE_API_BASE_URL || '').trim().replace(/\/$/, '')
export const API_BASE = rawApiBase
  ? /^https?:\/\//i.test(rawApiBase)
    ? rawApiBase
    : `https://${rawApiBase}`
  : ''

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, init)
  if (!res.ok) {
    let detail = `HTTP ${res.status}`
    try {
      const body = await res.json()
      detail = body.detail || JSON.stringify(body)
    } catch {
      detail = await res.text()
    }
    throw new Error(detail)
  }
  return res.json() as Promise<T>
}

export const api = {
  getSystemStatus: () => requestJson<SystemStatus>('/api/system/status'),
  getProviders: () => requestJson<ProviderInfo[]>('/api/providers'),
  getTools: () => requestJson<Array<Record<string, unknown>>>('/api/tools'),
  listRuns: () => requestJson<RunSummary[]>('/api/runs'),
  getRun: (runId: string) => requestJson<FactoryRunState>(`/api/runs/${runId}`),
  createRun: (formData: FormData) =>
    requestJson<FactoryRunState>('/api/runs', { method: 'POST', body: formData }),
  approveRequirements: (
    runId: string,
    payload: {
      approved_requirements: RequirementsSpec
      reviewer_note: string
      question_answers: Record<string, string>
    },
  ) =>
    requestJson<FactoryRunState>(`/api/runs/${runId}/approve`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  reviseRequirements: (
    runId: string,
    payload: {
      must_answer_topics?: string[]
      must_refuse_topics?: string[]
      assumptions?: string[]
      target_users?: string[]
      response_tone?: string
      reviewer_note?: string
    },
  ) =>
    requestJson<FactoryRunState>(`/api/runs/${runId}/revise`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  chat: (
    runId: string,
    payload: { message: string; output_language?: string | null; history: Array<{ role: string; content: string }> },
  ) =>
    requestJson<RuntimeChatResponse>(`/api/runs/${runId}/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  runRegression: (runId: string, formData: FormData) =>
    requestJson<RegressionReport>(`/api/runs/${runId}/regression`, {
      method: 'POST',
      body: formData,
    }),
  exportBundleUrl: (runId: string) => `${API_BASE}/api/runs/${runId}/export`,
  eventsUrl: (runId: string) => `${API_BASE}/api/runs/${runId}/events`,
}
