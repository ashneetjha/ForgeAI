import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { GitCompare, Upload } from 'lucide-react'
import { api } from '../services/api'
import { useActiveRun } from '../hooks/RunContext'
import { EmptyState, MetricCard, StatusBadge } from '../components/Badges'

export function RegressionPage() {
  const { t } = useTranslation()
  const { activeRun, refetchActiveRun } = useActiveRun()
  const [files, setFiles] = useState<File[]>([])
  const [running, setRunning] = useState(false)
  const [err, setErr] = useState<string | null>(null)

  if (!activeRun) {
    return <EmptyState title={t('regression.title')} description={t('common.noRuns')} />
  }

  const latest = activeRun.regression_reports[activeRun.regression_reports.length - 1]

  const handleRun = async () => {
    if (files.length === 0) {
      setErr('Select updated documents to compare against original SHA-256 fingerprints.')
      return
    }
    setErr(null)
    setRunning(true)
    try {
      const fd = new FormData()
      files.forEach((f) => fd.append('files', f))
      await api.runRegression(activeRun.run_id, fd)
      refetchActiveRun()
      setFiles([])
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Regression run failed')
    } finally {
      setRunning(false)
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{t('regression.title')}</h1>
        <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
          {t('regression.subtitle')}
        </p>
      </div>

      {/* Upload Updated Corpus */}
      <section className="surface-card p-5 space-y-3">
        <h2 className="text-sm font-semibold">{t('regression.uploadUpdated')}</h2>
        <div className="flex flex-wrap items-center gap-3">
          <label
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl border border-dashed text-xs font-medium cursor-pointer"
            style={{ borderColor: 'var(--accent-primary)', backgroundColor: 'var(--accent-primary-soft)' }}
          >
            <Upload size={14} style={{ color: 'var(--accent-primary)' }} />
            <span>{files.length > 0 ? `${files.length} updated file(s) ready` : 'Select Updated PDF / TXT / MD / CSV'}</span>
            <input
              type="file"
              multiple
              accept=".pdf,.txt,.md,.csv"
              className="hidden"
              onChange={(e) => setFiles(Array.from(e.target.files || []))}
            />
          </label>
          <button
            type="button"
            disabled={running}
            onClick={handleRun}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold text-white cursor-pointer disabled:opacity-60"
            style={{ backgroundColor: 'var(--accent-primary)' }}
          >
            <GitCompare size={14} />
            {running ? 'Running Regression...' : t('regression.runRegressionBtn')}
          </button>
        </div>
        {err && <p className="text-xs" style={{ color: 'var(--status-error)' }}>{err}</p>}
      </section>

      {latest ? (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <MetricCard label="Previous Score" value={`${Math.round(latest.previous_overall_score * 100)}%`} />
            <MetricCard label="New Score" value={`${Math.round(latest.new_overall_score * 100)}%`} accent="primary" />
            <MetricCard
              label="Score Difference"
              value={`${latest.score_difference >= 0 ? '+' : ''}${(latest.score_difference * 100).toFixed(1)}%`}
              accent={latest.score_difference >= 0 ? 'secondary' : 'warning'}
            />
            <MetricCard
              label="Newly Broken / Resolved"
              value={`${latest.newly_broken_cases.length} / ${latest.resolved_cases.length}`}
              accent={latest.newly_broken_cases.length > 0 ? 'warning' : 'secondary'}
            />
          </div>

          <section className="surface-card p-5 space-y-3">
            <h2 className="text-sm font-semibold">{t('regression.docDiffs')}</h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {latest.document_diffs.map((d) => (
                <div key={d.filename} className="surface-subtle p-3 flex items-center justify-between gap-2 text-xs">
                  <div className="min-w-0">
                    <div className="font-semibold truncate">{d.filename}</div>
                    <div className="font-mono text-[11px]" style={{ color: 'var(--text-secondary)' }}>
                      {d.previous_hash?.slice(0, 10) || '—'} → {d.new_hash?.slice(0, 10) || '—'}
                    </div>
                  </div>
                  <StatusBadge status={d.change_type} />
                </div>
              ))}
            </div>
            <div className="space-y-1 text-xs pt-2">
              {latest.recommended_actions.map((act, i) => (
                <p key={i} style={{ color: 'var(--text-secondary)' }}>• {act}</p>
              ))}
            </div>
          </section>

          <section className="surface-card p-5 space-y-3">
            <h2 className="text-sm font-semibold">{t('regression.caseImpact')}</h2>
            <div className="table-wrapper" tabIndex={0} role="region" aria-label="Regression case deltas">
              <table className="text-xs text-left">
                <thead>
                  <tr className="border-b" style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-secondary)' }}>
                    <th className="py-2 px-2.5">Case</th>
                    <th className="py-2 px-2.5">Question</th>
                    <th className="py-2 px-2.5">Old → New</th>
                    <th className="py-2 px-2.5">Delta</th>
                    <th className="py-2 px-2.5">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {latest.all_case_deltas.map((c) => (
                    <tr key={c.case_id} className="border-b last:border-b-0" style={{ borderColor: 'var(--border-subtle)' }}>
                      <th className="py-2.5 px-2.5 font-mono">{c.case_id}</th>
                      <td className="py-2.5 px-2.5 max-w-[320px] truncate">{c.question}</td>
                      <td className="py-2.5 px-2.5 font-mono">
                        {Math.round(c.previous_score * 100)}% → {Math.round(c.new_score * 100)}%
                      </td>
                      <td className="py-2.5 px-2.5 font-mono">
                        {c.delta >= 0 ? '+' : ''}{(c.delta * 100).toFixed(1)}%
                      </td>
                      <td className="py-2.5 px-2.5"><StatusBadge status={c.status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      ) : (
        <EmptyState
          title="No Regression Runs Yet"
          description="Select the HR Policy Demo to inspect the committed v1 → v2 regression report, or upload modified documents above."
        />
      )}
    </div>
  )
}
