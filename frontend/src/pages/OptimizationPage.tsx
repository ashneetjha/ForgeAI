import { useTranslation } from 'react-i18next'
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { useActiveRun } from '../hooks/RunContext'
import { EmptyState, StatusBadge } from '../components/Badges'

export function OptimizationPage() {
  const { t } = useTranslation()
  const { activeRun } = useActiveRun()

  if (!activeRun || !activeRun.initial_scorecard) {
    return <EmptyState title={t('optimization.title')} description={t('common.noRuns')} />
  }

  const chartData = [
    {
      step: 'Initial (Iter 0)',
      Overall: Math.round(activeRun.initial_scorecard.overall_score * 100),
      Grounded: Math.round(activeRun.initial_scorecard.groundedness_avg * 100),
      Citation: Math.round(activeRun.initial_scorecard.citation_avg * 100),
    },
    ...activeRun.optimization_history.map((it) => ({
      step: `Iter ${it.iteration}`,
      Overall: Math.round(it.after_score * 100),
      Grounded: Math.round(it.scorecard.groundedness_avg * 100),
      Citation: Math.round(it.scorecard.citation_avg * 100),
    })),
  ]

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{t('optimization.title')}</h1>
        <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
          {t('optimization.subtitle')}
        </p>
      </div>

      <section className="surface-card p-5 space-y-3">
        <h2 className="text-sm font-semibold">{t('optimization.scoreTrajectory')} (%)</h2>
        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" />
              <XAxis dataKey="step" tick={{ fill: 'var(--text-secondary)', fontSize: 12 }} />
              <YAxis domain={[0, 100]} tick={{ fill: 'var(--text-secondary)', fontSize: 12 }} />
              <Tooltip />
              <Line type="monotone" dataKey="Overall" stroke="#5146E5" strokeWidth={3} dot={{ r: 5 }} />
              <Line type="monotone" dataKey="Grounded" stroke="#0F9488" strokeWidth={2} />
              <Line type="monotone" dataKey="Citation" stroke="#D97706" strokeWidth={2} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </section>

      {activeRun.optimization_history.length === 0 ? (
        <div className="surface-card p-6 text-sm" style={{ color: 'var(--text-secondary)' }}>
          {t('optimization.noIterations')}
        </div>
      ) : (
        <div className="space-y-4">
          {activeRun.optimization_history.map((it) => (
            <section key={it.iteration} className="surface-card p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <span className="font-mono text-xs px-2.5 py-1 rounded-lg font-bold" style={{ backgroundColor: 'var(--accent-primary-soft)', color: 'var(--accent-primary)' }}>
                    Iteration {it.iteration} / 3
                  </span>
                  <span className="text-sm font-semibold">
                    {Math.round(it.before_score * 100)}% → {Math.round(it.after_score * 100)}% ({it.delta >= 0 ? '+' : ''}
                    {(it.delta * 100).toFixed(1)}%)
                  </span>
                </div>
                <StatusBadge status={it.succeeded ? 'completed' : it.kept_changes ? 'revised' : 'failed'} />
              </div>

              <p className="text-xs" style={{ color: 'var(--text-secondary)' }}>{it.notes}</p>

              {/* Critic Summary */}
              <div className="surface-subtle p-3.5 space-y-2 text-xs">
                <div className="font-semibold">Agent H (Critic) Diagnosis — {it.critic_report.total_failures} Failure(s)</div>
                <p style={{ color: 'var(--text-secondary)' }}>{it.critic_report.top_priority_action}</p>
                <div className="flex flex-wrap gap-2">
                  {Object.entries(it.critic_report.counts_by_category).map(([cat, count]) => (
                    <span key={cat} className="font-mono px-2 py-0.5 rounded bg-black/5 dark:bg-white/5">
                      {cat}: {count}
                    </span>
                  ))}
                </div>
              </div>

              {/* Allowlisted Patches */}
              <div className="space-y-2">
                <div className="text-xs font-semibold">Agent I (Optimizer) Allowlisted Patches</div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {it.patches_applied.map((p, idx) => (
                    <div key={idx} className="surface-subtle p-3 space-y-1 text-xs">
                      <div className="font-mono font-bold" style={{ color: 'var(--accent-primary)' }}>{p.patch_key}</div>
                      <div className="font-mono text-[11px]" style={{ color: 'var(--text-secondary)' }}>
                        {String(p.previous_value)} → <strong style={{ color: 'var(--text-primary)' }}>{String(p.new_value)}</strong>
                      </div>
                      <p>{p.reason}</p>
                      <div className="text-[11px] font-mono" style={{ color: 'var(--text-secondary)' }}>
                        Affected: {p.affected_case_ids.join(', ')}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </section>
          ))}
        </div>
      )}
    </div>
  )
}
