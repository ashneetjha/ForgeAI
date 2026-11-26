import { useTranslation } from 'react-i18next'
import { CheckCircle2, Download, ShieldAlert } from 'lucide-react'
import { api } from '../services/api'
import { useActiveRun } from '../hooks/RunContext'
import { EmptyState, ExecutionModeBadge, MetricCard, StatusBadge } from '../components/Badges'

export function ReportsPage() {
  const { t, i18n } = useTranslation()
  const { activeRun } = useActiveRun()
  const rpt = activeRun?.final_report
  const sec = activeRun?.security_audit
  const bud = activeRun?.budget_report

  if (!activeRun || !rpt) {
    return <EmptyState title={t('reports.title')} description={t('common.noRuns')} />
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{t('reports.title')}</h1>
          <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
            {t('reports.subtitle')}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <ExecutionModeBadge mode={rpt.execution_mode} />
          <StatusBadge status={rpt.verdict} />
          <a
            href={api.exportBundleUrl(activeRun.run_id)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold text-white"
            style={{ backgroundColor: 'var(--accent-primary)' }}
          >
            <Download size={14} />
            {t('common.exportBundle')}
          </a>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard label="Final Score" value={`${Math.round(rpt.final_score * 100)}%`} subtext={`Initial: ${Math.round(rpt.initial_score * 100)}% (${rpt.net_improvement >= 0 ? '+' : ''}${(rpt.net_improvement * 100).toFixed(1)}%)`} accent="primary" />
        <MetricCard label="Passed Cases" value={`${rpt.passed_cases}/${rpt.total_eval_cases}`} accent="secondary" />
        <MetricCard label="Security Audit" value={sec ? `${Math.round(sec.score * 100)}%` : '—'} subtext={sec?.passed ? 'PASSED' : 'REVIEW'} accent={sec?.passed ? 'secondary' : 'warning'} />
        <MetricCard label="Model Used" value={rpt.model_used} subtext={`Iterations: ${rpt.iterations_executed}/3`} />
      </div>

      {/* Executive Summary EN & HI */}
      <section className="surface-card p-5 space-y-3">
        <h2 className="text-sm font-semibold">Executive Summary (Agent J — Independent Auditor)</h2>
        <p className="text-sm leading-relaxed">{i18n.language === 'hi' && rpt.executive_summary_hi ? rpt.executive_summary_hi : rpt.executive_summary}</p>
        {rpt.executive_summary_hi && i18n.language !== 'hi' && (
          <p className="text-xs p-3 rounded-xl surface-subtle leading-relaxed">{rpt.executive_summary_hi}</p>
        )}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs pt-2">
          <div className="surface-subtle p-3"><strong>Groundability:</strong> {rpt.groundability_summary}</div>
          <div className="surface-subtle p-3"><strong>Multilingual:</strong> {rpt.multilingual_notes}</div>
          <div className="surface-subtle p-3"><strong>Security:</strong> {rpt.security_summary}</div>
        </div>
      </section>

      {/* Security Audit + Budget */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {sec && (
          <section className="surface-card p-5 space-y-3">
            <h2 className="text-sm font-semibold">{t('reports.securityAudit')}</h2>
            <ul className="space-y-1.5 text-xs">
              {sec.checks_passed.map((ch, i) => (
                <li key={i} className="flex items-start gap-2">
                  <CheckCircle2 size={14} className="shrink-0 mt-0.5" style={{ color: 'var(--accent-secondary)' }} />
                  <span>{ch}</span>
                </li>
              ))}
            </ul>
            {sec.findings.length > 0 && (
              <div className="space-y-1.5 pt-2 border-t" style={{ borderColor: 'var(--border-subtle)' }}>
                {sec.findings.map((f, i) => (
                  <div key={i} className="flex items-start gap-2 text-xs" style={{ color: 'var(--status-warning)' }}>
                    <ShieldAlert size={14} className="shrink-0 mt-0.5" />
                    <span>[{f.severity.toUpperCase()}] {f.description}</span>
                  </div>
                ))}
              </div>
            )}
          </section>
        )}

        {bud && (
          <section className="surface-card p-5 space-y-3">
            <h2 className="text-sm font-semibold">{t('reports.budgetReport')}</h2>
            <div className="grid grid-cols-2 gap-3 font-mono text-xs">
              <div className="surface-subtle p-3">LLM Calls: <strong>{bud.llm_calls_used} / {bud.config.max_llm_calls}</strong></div>
              <div className="surface-subtle p-3">Iterations: <strong>{bud.optimization_iterations_used} / {bud.config.max_iterations}</strong></div>
              <div className="surface-subtle p-3">Est. Input Tokens: <strong>{bud.estimated_input_tokens.toLocaleString()}</strong></div>
              <div className="surface-subtle p-3">Est. Output Tokens: <strong>{bud.estimated_output_tokens.toLocaleString()}</strong></div>
              <div className="surface-subtle p-3">Model Latency: <strong>{(bud.total_model_latency_ms / 1000).toFixed(1)}s</strong></div>
              <div className="surface-subtle p-3">Total Runtime: <strong>{bud.total_execution_seconds}s</strong></div>
            </div>
            <p className="text-xs" style={{ color: 'var(--accent-secondary)' }}>{bud.cost_label}</p>
            {bud.early_stopped && (
              <p className="text-xs font-medium" style={{ color: 'var(--status-warning)' }}>
                Early-Stop Decision: {bud.stop_reason}
              </p>
            )}
          </section>
        )}
      </div>

      {/* Honest Limitations & Unresolved Failures */}
      <section className="surface-card p-5 space-y-3">
        <h2 className="text-sm font-semibold">{t('reports.limitations')}</h2>
        <ul className="space-y-1 text-xs" style={{ color: 'var(--text-secondary)' }}>
          {rpt.known_limitations.map((lim, i) => (
            <li key={i}>• {lim}</li>
          ))}
        </ul>
        {rpt.unresolved_failures.length > 0 && (
          <div className="pt-2 border-t space-y-1" style={{ borderColor: 'var(--border-subtle)' }}>
            <div className="text-xs font-semibold" style={{ color: 'var(--status-error)' }}>
              Unresolved Evaluation Failures ({rpt.unresolved_failures.length})
            </div>
            {rpt.unresolved_failures.map((uf, i) => (
              <div key={i} className="text-xs font-mono" style={{ color: 'var(--text-secondary)' }}>• {uf}</div>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}
