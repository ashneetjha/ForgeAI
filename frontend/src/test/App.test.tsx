import { describe, expect, it, vi, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import '../i18n'
import App from '../App'

const mockRuns = [
  {
    run_id: 'hr_policy_demo',
    project_name: 'OceanTech HR Policy Assistant',
    brief: 'Bilingual HR assistant',
    mode: 'interactive',
    status: 'completed',
    current_stage: 'FINAL_REPORT',
    execution_mode: 'real_local_ollama',
    provider_id: 'ollama',
    model_name: 'qwen3:8b',
    is_demo_artifact: true,
    created_at: '2026-11-26T10:00:00Z',
    updated_at: '2026-11-26T10:05:00Z',
    document_count: 3,
    initial_score: 0.91,
    final_score: 0.96,
    passed_cases: 19,
    total_cases: 20,
    iterations_executed: 1,
    verdict: 'production_candidate',
    has_baseline: true,
    regression_count: 1,
  },
]

const mockStatus = {
  status: 'healthy',
  zero_cost_policy: true,
  hosted_free_tier_notice: 'Free tier notice',
  providers: [
    {
      provider_id: 'ollama',
      name: 'Ollama (Local Open-Weight)',
      execution_mode: 'real_local_ollama',
      available: true,
      models: ['qwen3:8b'],
      default_model: 'qwen3:8b',
      zero_cost: true,
      notes: 'Connected',
    },
  ],
  tools_count: 4,
  metrics: {
    total_runs: 2,
    agents_generated: 2,
    average_evaluation_score: 0.95,
    total_evaluation_cases: 40,
    passed_cases: 39,
    failed_cases: 1,
    average_optimization_improvement: 0.04,
    total_llm_calls: 60,
    total_estimated_tokens: 45000,
  },
  demo_datasets: [{ id: 'hr_policy', files: ['Leave_Policy_2026.pdf'] }],
}

beforeEach(() => {
  window.localStorage.clear()
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string) => {
      const u = String(url)
      if (u.includes('/api/system/status')) {
        return { ok: true, json: async () => mockStatus } as Response
      }
      if (u.includes('/api/providers')) {
        return { ok: true, json: async () => mockStatus.providers } as Response
      }
      if (u.includes('/api/tools')) {
        return { ok: true, json: async () => [{ name: 'calculator', description: 'Safe AST calculator' }] } as Response
      }
      if (u.endsWith('/api/runs')) {
        return { ok: true, json: async () => mockRuns } as Response
      }
      if (u.includes('/api/runs/hr_policy_demo')) {
        return {
          ok: true,
          json: async () => ({
            ...mockRuns[0],
            requested_language: 'bilingual',
            document_paths: [],
            document_fingerprints: {},
            stages: [],
            optimization_history: [],
            regression_reports: [],
            artifact_references: {},
          }),
        } as Response
      }
      return { ok: true, json: async () => ({}) } as Response
    }),
  )
})

describe('ForgeAI Bilingual Dashboard', () => {
  it('renders overview dashboard with real metrics and switches EN <-> HI and Light <-> Dark', async () => {
    const user = userEvent.setup()
    render(<App />)

    await waitFor(() => {
      expect(screen.getAllByText('Autonomous Multi-Agent Factory').length).toBeGreaterThan(0)
      expect(screen.getAllByText(/OceanTech HR Policy Assistant/).length).toBeGreaterThan(0)
    })

    // Switch language to Hindi
    const langBtn = screen.getByRole('button', { name: /switch language/i })
    await user.click(langBtn)
    await waitFor(() => {
      expect(screen.getAllByText('स्वायत्त मल्टी-एजेंट फ़ैक्टरी').length).toBeGreaterThan(0)
    })
    expect(document.documentElement.lang).toBe('hi')

    // Switch theme to Dark
    const themeBtn = screen.getByRole('button', { name: /switch to dark mode/i })
    await user.click(themeBtn)
    expect(document.documentElement.getAttribute('data-theme')).toBe('dark')

    // Navigate to New Agent Wizard
    const wizardLinks = screen.getAllByText('नया एजेंट विज़ार्ड')
    await user.click(wizardLinks[0])
    await waitFor(() => {
      expect(screen.getByText('नया एजेंट निर्माण विज़ार्ड')).toBeInTheDocument()
    })
  })
})
