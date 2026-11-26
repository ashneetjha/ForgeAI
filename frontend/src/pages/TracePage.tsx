import { useTranslation } from 'react-i18next'
import { useActiveRun } from '../hooks/RunContext'
import { EmptyState, StatusBadge } from '../components/Badges'

export function TracePage() {
  const { t } = useTranslation()
  const { activeRun } = useActiveRun()

  if (!activeRun) {
    return <EmptyState title={t('trace.title')} description={t('common.noRuns')} />
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{t('trace.title')}</h1>
        <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
          {t('trace.subtitle')}
        </p>
      </div>

      <section className="surface-card p-5">
        <div className="table-wrapper" tabIndex={0} role="region" aria-label="Execution trace table">
          <table className="text-xs text-left">
            <thead>
              <tr className="border-b" style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-secondary)' }}>
                <th className="py-2.5 px-3">Stage</th>
                <th className="py-2.5 px-3">Agent</th>
                <th className="py-2.5 px-3">Status</th>
                <th className="py-2.5 px-3">Duration</th>
                <th className="py-2.5 px-3">Output Summary</th>
              </tr>
            </thead>
            <tbody>
              {activeRun.stages.map((st) => (
                <tr key={st.stage_id} className="border-b last:border-b-0" style={{ borderColor: 'var(--border-subtle)' }}>
                  <th className="py-3 px-3 font-mono font-semibold">{st.stage_id}</th>
                  <td className="py-3 px-3">{st.agent_name}</td>
                  <td className="py-3 px-3"><StatusBadge status={st.status} /></td>
                  <td className="py-3 px-3 font-mono">{(st.duration_ms / 1000).toFixed(2)}s</td>
                  <td className="py-3 px-3" style={{ color: 'var(--text-secondary)' }}>
                    {st.output_summary || st.error || st.input_summary}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {activeRun.budget_report && activeRun.budget_report.events.length > 0 && (
        <section className="surface-card p-5 space-y-3">
          <h2 className="text-sm font-semibold">Telemetry & LLM Call Log ({activeRun.budget_report.events.length} events)</h2>
          <div className="surface-subtle p-3 max-h-72 overflow-y-auto font-mono text-[11px] space-y-1">
            {activeRun.budget_report.events.map((ev, idx) => (
              <div key={idx}>
                <span style={{ color: 'var(--accent-primary)' }}>[{ev.stage}]</span> {ev.action} — {ev.note}{' '}
                {ev.latency_ms > 0 ? `(${ev.latency_ms}ms, ~${ev.input_tokens_delta + ev.output_tokens_delta} tok)` : ''}
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  )
}
