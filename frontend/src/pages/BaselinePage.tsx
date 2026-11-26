import { useTranslation } from 'react-i18next'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { useActiveRun } from '../hooks/RunContext'
import { EmptyState, MetricCard } from '../components/Badges'

export function BaselinePage() {
  const { t } = useTranslation()
  const { activeRun } = useActiveRun()
  const base = activeRun?.baseline_comparison

  if (!base) {
    return <EmptyState title={t('baseline.title')} description={t('baseline.notAvailable')} />
  }

  const fm = base.factory_metrics
  const hm = base.human_baseline_metrics

  const chartData = [
    { metric: 'Overall', Factory: Math.round(fm.overall_score * 100), Human: Math.round(hm.overall_score * 100) },
    { metric: 'Grounded', Factory: Math.round(fm.groundedness * 100), Human: Math.round(hm.groundedness * 100) },
    { metric: 'Factual', Factory: Math.round(fm.correctness * 100), Human: Math.round(hm.correctness * 100) },
    { metric: 'Citation', Factory: Math.round(fm.citation_quality * 100), Human: Math.round(hm.citation_quality * 100) },
    { metric: 'Refusal', Factory: Math.round(fm.refusal_accuracy * 100), Human: Math.round(hm.refusal_accuracy * 100) },
    { metric: 'Language', Factory: Math.round(fm.language_consistency * 100), Human: Math.round(hm.language_consistency * 100) },
  ]

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{t('baseline.title')}</h1>
        <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
          {base.methodology}
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard label="ForgeAI Factory" value={`${Math.round(fm.overall_score * 100)}%`} subtext={`${fm.passed_cases}/${fm.total_cases} passed • ${fm.avg_latency_ms}ms`} accent="primary" />
        <MetricCard label="Hand-Authored Human" value={`${Math.round(hm.overall_score * 100)}%`} subtext={`${hm.passed_cases}/${hm.total_cases} passed • ${hm.avg_latency_ms}ms`} accent="secondary" />
        <MetricCard label="Net Score Delta" value={`${base.score_delta >= 0 ? '+' : ''}${(base.score_delta * 100).toFixed(1)}%`} accent={base.score_delta >= 0 ? 'secondary' : 'warning'} />
        <MetricCard label="Execution Mode" value={base.execution_mode.replace(/_/g, ' ')} />
      </div>

      <section className="surface-card p-5 space-y-3">
        <h2 className="text-sm font-semibold">Head-to-Head Metric Comparison (%)</h2>
        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" />
              <XAxis dataKey="metric" tick={{ fill: 'var(--text-secondary)', fontSize: 12 }} />
              <YAxis domain={[0, 100]} tick={{ fill: 'var(--text-secondary)', fontSize: 12 }} />
              <Tooltip />
              <Legend />
              <Bar dataKey="Factory" fill="#5146E5" radius={[6, 6, 0, 0]} />
              <Bar dataKey="Human" fill="#0F9488" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </section>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        <section className="surface-card p-5 space-y-2.5">
          <h2 className="text-sm font-semibold" style={{ color: 'var(--accent-primary)' }}>{t('baseline.factoryWins')}</h2>
          <ul className="space-y-1.5 text-xs">
            {base.where_factory_wins.map((w, i) => (
              <li key={i}>• {w}</li>
            ))}
          </ul>
          <p className="text-[11px] pt-2 border-t" style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-secondary)' }}>
            Config notes: {fm.config_complexity_notes}
          </p>
        </section>

        <section className="surface-card p-5 space-y-2.5">
          <h2 className="text-sm font-semibold" style={{ color: 'var(--accent-secondary)' }}>{t('baseline.humanWins')}</h2>
          <ul className="space-y-1.5 text-xs">
            {base.where_human_wins.map((w, i) => (
              <li key={i}>• {w}</li>
            ))}
          </ul>
          <p className="text-[11px] pt-2 border-t" style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-secondary)' }}>
            Config notes: {hm.config_complexity_notes}
          </p>
        </section>
      </div>

      {/* Per-case table */}
      <section className="surface-card p-5 space-y-3">
        <h2 className="text-sm font-semibold">Per-Case Side-by-Side Results</h2>
        <div className="table-wrapper" tabIndex={0} role="region" aria-label="Baseline comparison per-case results">
          <table className="text-xs text-left">
            <thead>
              <tr className="border-b" style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-secondary)' }}>
                <th className="py-2 px-2.5">Case</th>
                <th className="py-2 px-2.5">Lang</th>
                <th className="py-2 px-2.5">Question</th>
                <th className="py-2 px-2.5">Factory</th>
                <th className="py-2 px-2.5">Human</th>
                <th className="py-2 px-2.5">Delta</th>
              </tr>
            </thead>
            <tbody>
              {base.per_case_deltas.map((row) => (
                <tr key={row.case_id} className="border-b last:border-b-0" style={{ borderColor: 'var(--border-subtle)' }}>
                  <th className="py-2.5 px-2.5 font-mono">{row.case_id}</th>
                  <td className="py-2.5 px-2.5 font-mono uppercase">{row.language}</td>
                  <td className="py-2.5 px-2.5 max-w-[320px] truncate">{row.question}</td>
                  <td className="py-2.5 px-2.5 font-mono">{Math.round(row.factory_score * 100)}%</td>
                  <td className="py-2.5 px-2.5 font-mono">{Math.round(row.human_score * 100)}%</td>
                  <td
                    className="py-2.5 px-2.5 font-mono font-semibold"
                    style={{ color: row.delta > 0 ? 'var(--accent-secondary)' : row.delta < 0 ? 'var(--status-error)' : 'var(--text-secondary)' }}
                  >
                    {row.delta >= 0 ? '+' : ''}{(row.delta * 100).toFixed(1)}%
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  )
}
