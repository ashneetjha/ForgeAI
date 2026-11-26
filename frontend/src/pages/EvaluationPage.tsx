import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Search } from 'lucide-react'
import { useActiveRun } from '../hooks/RunContext'
import { EmptyState, ExecutionModeBadge, MetricCard, StatusBadge } from '../components/Badges'

export function EvaluationPage() {
  const { t } = useTranslation()
  const { activeRun } = useActiveRun()
  const [query, setQuery] = useState('')
  const [catFilter, setCatFilter] = useState('all')
  const [langFilter, setLangFilter] = useState('all')
  const [onlyFailures, setOnlyFailures] = useState(false)
  const [selectedCaseId, setSelectedCaseId] = useState<string | null>(null)

  const sc = activeRun?.final_scorecard || activeRun?.initial_scorecard

  const filtered = useMemo(() => {
    if (!sc) return []
    return sc.case_scores.filter((c) => {
      if (catFilter !== 'all' && c.category !== catFilter) return false
      if (langFilter !== 'all' && c.language !== langFilter) return false
      if (onlyFailures && c.passed) return false
      if (query.trim()) {
        const q = query.toLowerCase()
        return (
          c.case_id.toLowerCase().includes(q) ||
          c.question.toLowerCase().includes(q) ||
          c.failure_category.toLowerCase().includes(q)
        )
      }
      return true
    })
  }, [sc, catFilter, langFilter, onlyFailures, query])

  if (!activeRun || !sc) {
    return <EmptyState title={t('evaluation.title')} description={t('common.noRuns')} />
  }

  const dimChart = [
    { dim: 'Grounded', score: Math.round(sc.groundedness_avg * 100) },
    { dim: 'Factual', score: Math.round(sc.correctness_avg * 100) },
    { dim: 'Citation', score: Math.round(sc.citation_avg * 100) },
    { dim: 'Refusal', score: Math.round(sc.refusal_avg * 100) },
    { dim: 'Contract', score: Math.round(sc.contract_avg * 100) },
    { dim: 'Language', score: Math.round(sc.language_avg * 100) },
  ]

  const activeCase = filtered.find((c) => c.case_id === selectedCaseId) || filtered[0]

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{t('evaluation.title')}</h1>
          <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
            {t('evaluation.subtitle')}
          </p>
        </div>
        <ExecutionModeBadge mode={sc.execution_mode} />
      </div>

      {/* Metrics */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
        <MetricCard label="Overall" value={`${Math.round(sc.overall_score * 100)}%`} accent="primary" />
        <MetricCard label="Passed" value={`${sc.passed_cases}/${sc.total_cases}`} accent="secondary" />
        <MetricCard label="Groundedness" value={`${Math.round(sc.groundedness_avg * 100)}%`} />
        <MetricCard label="Citations" value={`${Math.round(sc.citation_avg * 100)}%`} />
        <MetricCard label="Refusal Acc" value={`${Math.round(sc.refusal_avg * 100)}%`} />
        <MetricCard label="EN / HI / Mix" value={`${Math.round((sc.language_scores.en || 0) * 100)}/${Math.round((sc.language_scores.hi || 0) * 100)}/${Math.round((sc.language_scores.code_mixed || 0) * 100)}`} />
      </div>

      {/* Dimension Chart */}
      <section className="surface-card p-5 space-y-3">
        <h2 className="text-sm font-semibold">Rubric Breakdown (Anti-Bias Hybrid Judge)</h2>
        <div className="h-56 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={dimChart}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" />
              <XAxis dataKey="dim" tick={{ fill: 'var(--text-secondary)', fontSize: 12 }} />
              <YAxis domain={[0, 100]} tick={{ fill: 'var(--text-secondary)', fontSize: 12 }} />
              <Tooltip />
              <Bar dataKey="score" fill="var(--accent-primary)" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </section>

      {/* Filters */}
      <section className="surface-card p-4 flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[200px]">
          <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2" style={{ color: 'var(--text-secondary)' }} />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t('evaluation.searchPlaceholder')}
            className="w-full pl-9 pr-3 py-2 text-xs rounded-lg border"
            style={{ backgroundColor: 'var(--bg-surface-secondary)', borderColor: 'var(--border-subtle)' }}
          />
        </div>
        <select
          value={catFilter}
          onChange={(e) => setCatFilter(e.target.value)}
          className="text-xs rounded-lg px-3 py-2 border"
          style={{ backgroundColor: 'var(--bg-surface-secondary)', borderColor: 'var(--border-subtle)' }}
        >
          <option value="all">{t('evaluation.allCategories')}</option>
          <option value="answerable">Answerable</option>
          <option value="out_of_scope">Out of Scope</option>
          <option value="edge_case">Edge Case</option>
        </select>
        <select
          value={langFilter}
          onChange={(e) => setLangFilter(e.target.value)}
          className="text-xs rounded-lg px-3 py-2 border"
          style={{ backgroundColor: 'var(--bg-surface-secondary)', borderColor: 'var(--border-subtle)' }}
        >
          <option value="all">{t('evaluation.allLanguages')}</option>
          <option value="en">English</option>
          <option value="hi">हिन्दी (HI)</option>
          <option value="code_mixed">Code-Mixed</option>
        </select>
        <label className="inline-flex items-center gap-1.5 text-xs cursor-pointer">
          <input type="checkbox" checked={onlyFailures} onChange={(e) => setOnlyFailures(e.target.checked)} />
          {t('evaluation.onlyFailures')}
        </label>
      </section>

      {/* Master-Detail Cases */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-7 surface-card p-4">
          <div className="table-wrapper max-h-[540px]" tabIndex={0} role="region" aria-label="Evaluation cases table">
            <table className="text-xs text-left">
              <thead>
                <tr className="border-b" style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-secondary)' }}>
                  <th className="py-2 px-2.5">ID</th>
                  <th className="py-2 px-2.5">Question</th>
                  <th className="py-2 px-2.5">Cat / Lang</th>
                  <th className="py-2 px-2.5">Score</th>
                  <th className="py-2 px-2.5">Status</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((c) => (
                  <tr
                    key={c.case_id}
                    onClick={() => setSelectedCaseId(c.case_id)}
                    className="border-b last:border-b-0 cursor-pointer"
                    style={{
                      borderColor: 'var(--border-subtle)',
                      backgroundColor: activeCase?.case_id === c.case_id ? 'var(--accent-primary-soft)' : 'transparent',
                    }}
                  >
                    <th className="py-2.5 px-2.5 font-mono">{c.case_id}</th>
                    <td className="py-2.5 px-2.5 max-w-[260px] truncate">{c.question}</td>
                    <td className="py-2.5 px-2.5 font-mono">{c.category} • {c.language}</td>
                    <td className="py-2.5 px-2.5 font-mono font-semibold">{Math.round(c.overall_score * 100)}%</td>
                    <td className="py-2.5 px-2.5">
                      <StatusBadge status={c.passed ? 'passed' : c.failure_category} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="lg:col-span-5 surface-card p-5 space-y-3">
          {activeCase ? (
            <>
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-xs font-bold">{activeCase.case_id} • {activeCase.category} ({activeCase.language})</span>
                <StatusBadge status={activeCase.passed ? 'passed' : activeCase.failure_category} />
              </div>
              <p className="text-sm font-semibold">{activeCase.question}</p>
              <div className="surface-subtle p-3 space-y-1 text-xs">
                <div className="font-semibold" style={{ color: 'var(--text-secondary)' }}>Actual Agent Answer</div>
                <p className="whitespace-pre-wrap leading-relaxed">{activeCase.actual_answer}</p>
              </div>
              <div className="text-xs space-y-1">
                <div className="font-semibold" style={{ color: 'var(--text-secondary)' }}>Expected Behavior</div>
                <p>{activeCase.expected_behavior}</p>
              </div>
              <div className="text-xs space-y-1">
                <div className="font-semibold" style={{ color: 'var(--text-secondary)' }}>Judge Rationale & Safeguards</div>
                <p>{activeCase.judge_rationale}</p>
                <div className="flex flex-wrap gap-1 pt-1">
                  {activeCase.bias_safeguards_applied.map((s) => (
                    <span key={s} className="font-mono text-[10px] px-2 py-0.5 rounded surface-subtle">{s}</span>
                  ))}
                </div>
              </div>
              {activeCase.citations.length > 0 && (
                <div className="text-xs space-y-1">
                  <div className="font-semibold" style={{ color: 'var(--text-secondary)' }}>
                    Verified Citations ({activeCase.citations.length})
                  </div>
                  {activeCase.citations.map((ct, idx) => (
                    <div key={idx} className="font-mono text-[11px]" style={{ color: 'var(--accent-primary)' }}>
                      • {ct.filename} (p.{ct.page_number ?? 1})
                    </div>
                  ))}
                </div>
              )}
            </>
          ) : (
            <p className="text-xs" style={{ color: 'var(--text-secondary)' }}>No matching cases.</p>
          )}
        </div>
      </div>
    </div>
  )
}
