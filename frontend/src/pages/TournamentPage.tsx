import { useTranslation } from 'react-i18next'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Trophy } from 'lucide-react'
import { useActiveRun } from '../hooks/RunContext'
import { EmptyState } from '../components/Badges'

export function TournamentPage() {
  const { t } = useTranslation()
  const { activeRun } = useActiveRun()
  const tour = activeRun?.prompt_tournament

  if (!tour) {
    return <EmptyState title={t('tournament.title')} description={t('common.noRuns')} />
  }

  const chartData = tour.candidates.map((c) => ({
    name: c.strategy_name.split(' ').slice(0, 2).join(' '),
    Calibration: Math.round(c.calibration_score * 100),
    Validation: Math.round(c.validation_score * 100),
    Composite: Math.round(c.composite_score * 100),
  }))

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{t('tournament.title')}</h1>
        <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
          {t('tournament.subtitle')}
        </p>
      </div>

      {/* Winner Banner */}
      <section className="surface-card p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-start gap-3">
          <div className="p-2.5 rounded-xl" style={{ backgroundColor: 'var(--accent-secondary-soft)', color: 'var(--accent-secondary)' }}>
            <Trophy size={22} />
          </div>
          <div>
            <div className="text-xs font-semibold uppercase" style={{ color: 'var(--accent-secondary)' }}>
              {t('tournament.winner')}
            </div>
            <div className="text-lg font-bold">{tour.winning_strategy_name}</div>
            <p className="text-xs mt-1" style={{ color: 'var(--text-secondary)' }}>
              {tour.selection_reason}
            </p>
          </div>
        </div>
        <div className="text-xs font-mono surface-subtle px-3 py-2 shrink-0">
          Split: {tour.calibration_case_count} cal / {tour.validation_case_count} held-out val
        </div>
      </section>

      {/* Chart */}
      <section className="surface-card p-5 space-y-3">
        <h2 className="text-sm font-semibold">{t('tournament.candidates')} — Score Comparison (%)</h2>
        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" />
              <XAxis dataKey="name" tick={{ fill: 'var(--text-secondary)', fontSize: 12 }} />
              <YAxis domain={[0, 100]} tick={{ fill: 'var(--text-secondary)', fontSize: 12 }} />
              <Tooltip />
              <Legend />
              <Bar dataKey="Calibration" fill="#5146E5" radius={[6, 6, 0, 0]} />
              <Bar dataKey="Validation" fill="#0F9488" radius={[6, 6, 0, 0]} />
              <Bar dataKey="Composite" fill="#D97706" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
        <p className="text-xs font-mono" style={{ color: 'var(--text-secondary)' }}>
          {t('tournament.formula')}: {tour.scoring_formula}
        </p>
      </section>

      {/* Candidate Cards */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {tour.candidates.map((c) => {
          const isWinner = c.candidate_id === tour.winning_candidate_id
          return (
            <div
              key={c.candidate_id}
              className="surface-card p-5 space-y-3"
              style={isWinner ? { borderColor: 'var(--accent-secondary)', borderWidth: '2px' } : undefined}
            >
              <div className="flex items-center justify-between gap-2">
                <h3 className="font-semibold text-sm">{c.strategy_name}</h3>
                {isWinner && (
                  <span className="text-[11px] font-bold px-2 py-0.5 rounded-full" style={{ backgroundColor: 'var(--accent-secondary-soft)', color: 'var(--accent-secondary)' }}>
                    WINNER
                  </span>
                )}
              </div>
              <p className="text-xs" style={{ color: 'var(--text-secondary)' }}>{c.description}</p>
              <div className="grid grid-cols-3 gap-2 text-center font-mono text-xs">
                <div className="surface-subtle p-2">
                  <div style={{ color: 'var(--text-secondary)' }}>Cal</div>
                  <div className="font-bold">{Math.round(c.calibration_score * 100)}%</div>
                </div>
                <div className="surface-subtle p-2">
                  <div style={{ color: 'var(--text-secondary)' }}>Val</div>
                  <div className="font-bold">{Math.round(c.validation_score * 100)}%</div>
                </div>
                <div className="surface-subtle p-2">
                  <div style={{ color: 'var(--text-secondary)' }}>Comp</div>
                  <div className="font-bold" style={{ color: 'var(--accent-primary)' }}>{Math.round(c.composite_score * 100)}%</div>
                </div>
              </div>
              <div className="space-y-1 text-xs">
                <div className="font-semibold">Observed Weaknesses:</div>
                {c.weaknesses.map((w, i) => (
                  <p key={i} style={{ color: 'var(--text-secondary)' }}>• {w}</p>
                ))}
              </div>
              <details className="text-xs">
                <summary className="cursor-pointer font-semibold" style={{ color: 'var(--accent-primary)' }}>
                  Inspect Candidate System Prompt
                </summary>
                <pre className="surface-subtle p-2.5 mt-2 whitespace-pre-wrap text-[11px]">{c.system_prompt}</pre>
              </details>
            </div>
          )
        })}
      </div>
    </div>
  )
}
