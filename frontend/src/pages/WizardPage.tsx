import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router-dom'
import { Rocket, Upload } from 'lucide-react'
import { api } from '../services/api'
import { useActiveRun } from '../hooks/RunContext'

const wizardSchema = z.object({
  project_name: z.string().min(3, 'Enter a project name (min 3 characters)'),
  brief: z.string().min(15, 'Describe the agent brief (min 15 characters)'),
  mode: z.enum(['autonomous', 'interactive']),
  language: z.enum(['bilingual', 'en', 'hi']),
  provider_id: z.string(),
  demo_dataset: z.string().optional(),
  max_llm_calls: z.coerce.number().min(5).max(300),
  max_estimated_tokens: z.coerce.number().min(5000).max(1000000),
  max_iterations: z.coerce.number().min(0).max(3),
  retrieval_method: z.enum(['hybrid_rrf', 'bm25', 'semantic_tfidf']),
  top_k: z.coerce.number().min(1).max(15),
  bm25_weight: z.coerce.number().min(0).max(1),
})

type WizardForm = z.infer<typeof wizardSchema>

export function WizardPage() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { setActiveRunId, refetchRuns } = useActiveRun()
  const [files, setFiles] = useState<File[]>([])
  const [submitError, setSubmitError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  const statusQuery = useQuery({ queryKey: ['system-status'], queryFn: api.getSystemStatus })
  const providers = statusQuery.data?.providers || []
  const datasets = statusQuery.data?.demo_datasets || []

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<WizardForm>({
    resolver: zodResolver(wizardSchema),
    defaultValues: {
      project_name: '',
      brief: '',
      mode: 'autonomous',
      language: 'bilingual',
      provider_id: 'auto',
      demo_dataset: '',
      max_llm_calls: 45,
      max_estimated_tokens: 120000,
      max_iterations: 3,
      retrieval_method: 'hybrid_rrf',
      top_k: 5,
      bm25_weight: 0.55,
    },
  })

  const onSubmit = async (values: WizardForm) => {
    setSubmitError(null)
    if (files.length === 0 && !values.demo_dataset) {
      setSubmitError('Upload at least one PDF/TXT/MD/CSV document or choose a bundled sample dataset.')
      return
    }
    setSubmitting(true)
    try {
      const fd = new FormData()
      fd.append('project_name', values.project_name)
      fd.append('brief', values.brief)
      fd.append('mode', values.mode)
      fd.append('language', values.language)
      fd.append('provider_id', values.provider_id)
      if (values.demo_dataset) fd.append('demo_dataset', values.demo_dataset)
      fd.append('max_llm_calls', String(values.max_llm_calls))
      fd.append('max_estimated_tokens', String(values.max_estimated_tokens))
      fd.append('max_iterations', String(values.max_iterations))
      fd.append('retrieval_method', values.retrieval_method)
      fd.append('top_k', String(values.top_k))
      fd.append('bm25_weight', String(values.bm25_weight))
      for (const f of files) {
        fd.append('files', f)
      }
      const created = await api.createRun(fd)
      setActiveRunId(created.run_id)
      refetchRuns()
      navigate(values.mode === 'interactive' ? '/checkpoint' : '/monitor')
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : 'Failed to start factory run')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{t('wizard.title')}</h1>
        <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
          {t('wizard.subtitle')}
        </p>
      </div>

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
        <div className="surface-card p-6 space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="space-y-1.5">
              <label className="text-xs font-semibold uppercase tracking-wide" style={{ color: 'var(--text-secondary)' }}>
                {t('wizard.projectName')}
              </label>
              <input
                type="text"
                {...register('project_name')}
                placeholder="e.g., Campus HR Policy Assistant"
                className="w-full rounded-xl px-3.5 py-2.5 text-sm border"
                style={{ backgroundColor: 'var(--bg-surface-secondary)', borderColor: 'var(--border-subtle)' }}
              />
              {errors.project_name && <p className="text-xs" style={{ color: 'var(--status-error)' }}>{errors.project_name.message}</p>}
            </div>

            <div className="space-y-1.5">
              <label className="text-xs font-semibold uppercase tracking-wide" style={{ color: 'var(--text-secondary)' }}>
                {t('wizard.mode')}
              </label>
              <select
                {...register('mode')}
                className="w-full rounded-xl px-3.5 py-2.5 text-sm border"
                style={{ backgroundColor: 'var(--bg-surface-secondary)', borderColor: 'var(--border-subtle)' }}
              >
                <option value="autonomous">{t('wizard.autonomous')}</option>
                <option value="interactive">{t('wizard.interactive')}</option>
              </select>
            </div>
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-semibold uppercase tracking-wide" style={{ color: 'var(--text-secondary)' }}>
              {t('wizard.brief')}
            </label>
            <textarea
              rows={4}
              {...register('brief')}
              placeholder="I need a bilingual HR assistant that answers employee leave, attendance, and health insurance questions with citations..."
              className="w-full rounded-xl px-3.5 py-2.5 text-sm border"
              style={{ backgroundColor: 'var(--bg-surface-secondary)', borderColor: 'var(--border-subtle)' }}
            />
            {errors.brief && <p className="text-xs" style={{ color: 'var(--status-error)' }}>{errors.brief.message}</p>}
          </div>

          {/* File Upload + Sample Dataset */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="space-y-1.5">
              <label className="text-xs font-semibold uppercase tracking-wide" style={{ color: 'var(--text-secondary)' }}>
                {t('wizard.uploadLabel')}
              </label>
              <label
                className="flex flex-col items-center justify-center gap-2 p-4 rounded-xl border border-dashed cursor-pointer text-center"
                style={{ borderColor: 'var(--accent-primary)', backgroundColor: 'var(--accent-primary-soft)' }}
              >
                <Upload size={20} style={{ color: 'var(--accent-primary)' }} />
                <span className="text-xs font-medium">
                  {files.length > 0 ? `${files.length} file(s) selected` : 'Click to attach PDF, TXT, MD, or CSV'}
                </span>
                <input
                  type="file"
                  multiple
                  accept=".pdf,.txt,.md,.csv"
                  className="hidden"
                  onChange={(e) => setFiles(Array.from(e.target.files || []))}
                />
              </label>
              {files.length > 0 && (
                <ul className="text-xs font-mono space-y-0.5" style={{ color: 'var(--text-secondary)' }}>
                  {files.map((f) => (
                    <li key={f.name}>• {f.name} ({(f.size / 1024).toFixed(1)} KB)</li>
                  ))}
                </ul>
              )}
            </div>

            <div className="space-y-1.5">
              <label className="text-xs font-semibold uppercase tracking-wide" style={{ color: 'var(--text-secondary)' }}>
                {t('wizard.orDemoDataset')}
              </label>
              <select
                {...register('demo_dataset')}
                className="w-full rounded-xl px-3.5 py-2.5 text-sm border"
                style={{ backgroundColor: 'var(--bg-surface-secondary)', borderColor: 'var(--border-subtle)' }}
              >
                <option value="">— Use uploaded files only —</option>
                {datasets.map((ds) => (
                  <option key={ds.id} value={ds.id}>
                    {ds.id} ({ds.files.length} files)
                  </option>
                ))}
              </select>
              <p className="text-xs" style={{ color: 'var(--text-secondary)' }}>
                Max 15 MB per file, strict extension & MIME validation, zero untrusted code execution.
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="space-y-1.5">
              <label className="text-xs font-semibold uppercase tracking-wide" style={{ color: 'var(--text-secondary)' }}>
                {t('wizard.language')}
              </label>
              <select
                {...register('language')}
                className="w-full rounded-xl px-3.5 py-2.5 text-sm border"
                style={{ backgroundColor: 'var(--bg-surface-secondary)', borderColor: 'var(--border-subtle)' }}
              >
                <option value="bilingual">Bilingual (English + हिन्दी + Code-Mixed)</option>
                <option value="en">English Primary (+ Hindi Support)</option>
                <option value="hi">हिन्दी Primary (+ English Support)</option>
              </select>
            </div>

            <div className="space-y-1.5">
              <label className="text-xs font-semibold uppercase tracking-wide" style={{ color: 'var(--text-secondary)' }}>
                {t('wizard.provider')}
              </label>
              <select
                {...register('provider_id')}
                className="w-full rounded-xl px-3.5 py-2.5 text-sm border"
                style={{ backgroundColor: 'var(--bg-surface-secondary)', borderColor: 'var(--border-subtle)' }}
              >
                <option value="auto">Auto (Local Ollama → Free Remote → Explicit Mock)</option>
                {providers.map((p) => (
                  <option key={p.provider_id} value={p.provider_id} disabled={!p.available}>
                    {p.name} {p.available ? '(Available)' : '(Offline)'}
                  </option>
                ))}
              </select>
            </div>
          </div>
        </div>

        {/* Budget + Retrieval Controls */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="surface-card p-5 space-y-3">
            <h2 className="text-sm font-semibold">{t('wizard.budgetTitle')}</h2>
            <div className="grid grid-cols-3 gap-3">
              <div>
                <label className="text-xs" style={{ color: 'var(--text-secondary)' }}>{t('wizard.maxCalls')}</label>
                <input
                  type="number"
                  {...register('max_llm_calls')}
                  className="mt-1 w-full rounded-lg px-2.5 py-1.5 text-sm border font-mono"
                  style={{ backgroundColor: 'var(--bg-surface-secondary)', borderColor: 'var(--border-subtle)' }}
                />
              </div>
              <div>
                <label className="text-xs" style={{ color: 'var(--text-secondary)' }}>{t('wizard.maxTokens')}</label>
                <input
                  type="number"
                  {...register('max_estimated_tokens')}
                  className="mt-1 w-full rounded-lg px-2.5 py-1.5 text-sm border font-mono"
                  style={{ backgroundColor: 'var(--bg-surface-secondary)', borderColor: 'var(--border-subtle)' }}
                />
              </div>
              <div>
                <label className="text-xs" style={{ color: 'var(--text-secondary)' }}>{t('wizard.maxIters')}</label>
                <input
                  type="number"
                  min={0}
                  max={3}
                  {...register('max_iterations')}
                  className="mt-1 w-full rounded-lg px-2.5 py-1.5 text-sm border font-mono"
                  style={{ backgroundColor: 'var(--bg-surface-secondary)', borderColor: 'var(--border-subtle)' }}
                />
              </div>
            </div>
          </div>

          <div className="surface-card p-5 space-y-3">
            <h2 className="text-sm font-semibold">{t('wizard.retrievalTitle')}</h2>
            <div className="grid grid-cols-3 gap-3">
              <div>
                <label className="text-xs" style={{ color: 'var(--text-secondary)' }}>Method</label>
                <select
                  {...register('retrieval_method')}
                  className="mt-1 w-full rounded-lg px-2 py-1.5 text-xs border"
                  style={{ backgroundColor: 'var(--bg-surface-secondary)', borderColor: 'var(--border-subtle)' }}
                >
                  <option value="hybrid_rrf">Hybrid RRF</option>
                  <option value="bm25">BM25 Only</option>
                  <option value="semantic_tfidf">TF-IDF Cosine</option>
                </select>
              </div>
              <div>
                <label className="text-xs" style={{ color: 'var(--text-secondary)' }}>Top-K</label>
                <input
                  type="number"
                  {...register('top_k')}
                  className="mt-1 w-full rounded-lg px-2.5 py-1.5 text-sm border font-mono"
                  style={{ backgroundColor: 'var(--bg-surface-secondary)', borderColor: 'var(--border-subtle)' }}
                />
              </div>
              <div>
                <label className="text-xs" style={{ color: 'var(--text-secondary)' }}>BM25 Wt</label>
                <input
                  type="number"
                  step="0.05"
                  {...register('bm25_weight')}
                  className="mt-1 w-full rounded-lg px-2.5 py-1.5 text-sm border font-mono"
                  style={{ backgroundColor: 'var(--bg-surface-secondary)', borderColor: 'var(--border-subtle)' }}
                />
              </div>
            </div>
          </div>
        </div>

        {submitError && (
          <div
            className="rounded-xl p-3.5 text-sm font-medium"
            style={{ backgroundColor: 'var(--status-error-soft)', color: 'var(--status-error)' }}
          >
            {submitError}
          </div>
        )}

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={submitting}
            className="inline-flex items-center gap-2 px-6 py-3 rounded-xl text-sm font-semibold text-white cursor-pointer disabled:opacity-60"
            style={{ backgroundColor: 'var(--accent-primary)' }}
          >
            <Rocket size={16} />
            {submitting ? t('wizard.launching') : t('wizard.launch')}
          </button>
        </div>
      </form>
    </div>
  )
}
