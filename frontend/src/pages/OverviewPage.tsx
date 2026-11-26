import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowRight, MessageSquare, PlusCircle, Sparkles } from 'lucide-react'
import { api } from '../services/api'
import { useActiveRun } from '../hooks/RunContext'
import { EmptyState, ExecutionModeBadge, MetricCard, StatusBadge } from '../components/Badges'

const PIPELINE_STEPS = [
  'A: Intake',
  'B: Doc Intel',
  'C: Groundability',
  'S3: Checkpoint',
  'D: Architect',
  'S1: Tournament',
  'E: Eval Gen',
  'F+G: Eval Judge',
  'H+I: Critic/Opt',
  'J: Audit',
]

export function OverviewPage() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { runs, setActiveRunId } = useActiveRun()
  const statusQuery = useQuery({
    queryKey: ['system-status'],
    queryFn: api.getSystemStatus,
    refetchInterval: 15000,
  })

  const metrics = statusQuery.data?.metrics

  return (
    <div className="space-y-6">
      {/* Hero Banner */}
      <section className="surface-card p-6 sm:p-7 relative overflow-hidden">
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
          <div className="space-y-2 max-w-2xl">
            <div
              className="inline-flex items-center gap-1.5 text-xs font-semibold px-2.5 py-1 rounded-full"
              style={{ backgroundColor: 'var(--accent-primary-soft)', color: 'var(--accent-primary)' }}
            >
              <Sparkles size={13} />
              <span>10 Specialized Agents • English + हिन्दी • Zero-Cost Policy</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-bold tracking-tight">{t('overview.title')}</h1>
            <p className="text-sm sm:text-base" style={{ color: 'var(--text-secondary)' }}>
              {t('overview.subtitle')}
            </p>
          </div>
          <div className="flex flex-wrap gap-2.5 shrink-0">
            <Link
              to="/wizard"
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-sm font-semibold text-white transition-opacity hover:opacity-90"
              style={{ backgroundColor: 'var(--accent-primary)' }}
            >
              <PlusCircle size={16} />
              {t('overview.launchWizard')}
            </Link>
            <Link
              to="/playground"
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-sm font-semibold border transition-colors"
              style={{
                backgroundColor: 'var(--bg-surface-secondary)',
                borderColor: 'var(--border-subtle)',
                color: 'var(--text-primary)',
              }}
            >
              <MessageSquare size={16} />
              {t('overview.openPlayground')}
            </Link>
          </div>
        </div>
        <p className="mt-4 text-xs" style={{ color: 'var(--text-secondary)' }}>
          {t('common.coldStartNotice')}
        </p>
      </section>

      {/* KPI Grid */}
      <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
        <MetricCard label={t('overview.totalRuns')} value={metrics?.total_runs ?? runs.length} accent="primary" />
        <MetricCard label={t('overview.agentsGenerated')} value={metrics?.agents_generated ?? 0} accent="secondary" />
        <MetricCard
          label={t('overview.avgScore')}
          value={metrics ? `${Math.round(metrics.average_evaluation_score * 100)}%` : '—'}
          accent="primary"
        />
        <MetricCard
          label={t('overview.evalCases')}
          value={metrics ? `${metrics.passed_cases}/${metrics.total_evaluation_cases}` : '—'}
          subtext={metrics ? `${metrics.failed_cases} ${t('common.failed').toLowerCase()}` : ''}
          accent="secondary"
        />
        <MetricCard
          label={t('overview.optLift')}
          value={metrics ? `${metrics.average_optimization_improvement >= 0 ? '+' : ''}${(metrics.average_optimization_improvement * 100).toFixed(1)}%` : '—'}
          accent="secondary"
        />
        <MetricCard
          label={t('overview.budgetUsed')}
          value={metrics ? `${metrics.total_llm_calls}` : '0'}
          subtext={metrics ? `~${metrics.total_estimated_tokens.toLocaleString()} est. tok` : ''}
          accent="warning"
        />
      </section>

      {/* 10-Agent Pipeline Strip */}
      <section className="surface-card p-5 space-y-3">
        <h2 className="text-sm font-semibold uppercase tracking-wide" style={{ color: 'var(--text-secondary)' }}>
          {t('overview.pipelineArch')}
        </h2>
        <div className="flex flex-wrap items-center gap-2">
          {PIPELINE_STEPS.map((step, i) => (
            <div key={step} className="flex items-center gap-2">
              <span
                className="px-2.5 py-1.5 rounded-lg text-xs font-medium border"
                style={{
                  backgroundColor: 'var(--bg-surface-secondary)',
                  borderColor: 'var(--border-subtle)',
                  color: 'var(--text-primary)',
                }}
              >
                {step}
              </span>
              {i < PIPELINE_STEPS.length - 1 && (
                <ArrowRight size={13} style={{ color: 'var(--text-secondary)' }} className="hidden sm:inline" />
              )}
            </div>
          ))}
        </div>
      </section>

      {/* Runs Table */}
      <section className="surface-card p-5 space-y-4">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-base font-semibold">{t('overview.recentRuns')}</h2>
          <span className="text-xs font-mono" style={{ color: 'var(--text-secondary)' }}>
            {runs.length} run(s)
          </span>
        </div>

        {runs.length === 0 ? (
          <EmptyState title={t('overview.recentRuns')} description={t('common.noRuns')} />
        ) : (
          <div className="table-wrapper" tabIndex={0} role="region" aria-label="Factory runs table">
            <table className="text-sm text-left">
              <thead>
                <tr className="border-b" style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-secondary)' }}>
                  <th className="py-2.5 px-3 font-medium">Project</th>
                  <th className="py-2.5 px-3 font-medium">Provider Mode</th>
                  <th className="py-2.5 px-3 font-medium">Status</th>
                  <th className="py-2.5 px-3 font-medium">Score (Init → Final)</th>
                  <th className="py-2.5 px-3 font-medium">Cases</th>
                  <th className="py-2.5 px-3 font-medium">Action</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((r) => (
                  <tr
                    key={r.run_id}
                    className="border-b last:border-b-0 hover:opacity-95"
                    style={{ borderColor: 'var(--border-subtle)' }}
                  >
                    <th className="py-3 px-3 font-medium text-left">
                      <div className="flex flex-col gap-0.5">
                        <span className="font-semibold">{r.project_name}</span>
                        <span className="text-xs font-mono" style={{ color: 'var(--text-secondary)' }}>
                          {r.run_id} {r.is_demo_artifact ? `• ${t('common.demoBadge')}` : ''}
                        </span>
                      </div>
                    </th>
                    <td className="py-3 px-3">
                      <ExecutionModeBadge mode={r.execution_mode} />
                    </td>
                    <td className="py-3 px-3">
                      <StatusBadge status={r.verdict || r.status} />
                    </td>
                    <td className="py-3 px-3 font-mono text-xs">
                      {r.initial_score !== null && r.final_score !== null
                        ? `${Math.round(r.initial_score * 100)}% → ${Math.round(r.final_score * 100)}%`
                        : '—'}
                    </td>
                    <td className="py-3 px-3 font-mono text-xs">
                      {r.passed_cases !== null && r.total_cases !== null
                        ? `${r.passed_cases}/${r.total_cases}`
                        : '—'}
                    </td>
                    <td className="py-3 px-3">
                      <button
                        type="button"
                        onClick={() => {
                          setActiveRunId(r.run_id)
                          navigate('/evaluation')
                        }}
                        className="text-xs font-semibold px-3 py-1.5 rounded-lg cursor-pointer"
                        style={{ backgroundColor: 'var(--accent-primary-soft)', color: 'var(--accent-primary)' }}
                      >
                        Inspect →
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}
