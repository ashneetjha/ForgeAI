import { useTranslation } from 'react-i18next'
import { ShieldAlert, FileText, AlertTriangle } from 'lucide-react'
import { useActiveRun } from '../hooks/RunContext'
import { EmptyState, MetricCard, StatusBadge } from '../components/Badges'

export function DocumentsPage() {
  const { t } = useTranslation()
  const { activeRun } = useActiveRun()

  if (!activeRun || !activeRun.document_inventory) {
    return <EmptyState title={t('documents.title')} description={t('common.noRuns')} />
  }

  const inv = activeRun.document_inventory
  const ground = activeRun.groundability_report

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{t('documents.title')}</h1>
        <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
          {t('documents.subtitle')}
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard label="Indexed Files" value={inv.total_documents} accent="primary" />
        <MetricCard label="Total Chunks" value={inv.total_chunks} accent="secondary" />
        <MetricCard
          label="Groundability"
          value={ground ? `${Math.round(ground.overall_groundability_score * 100)}%` : '—'}
          accent="secondary"
        />
        <MetricCard
          label="Injection Findings"
          value={ground?.prompt_injection_findings.length ?? 0}
          accent={ground && ground.prompt_injection_findings.length > 0 ? 'warning' : 'secondary'}
        />
      </div>

      {/* Document Inventory Table */}
      <section className="surface-card p-5 space-y-4">
        <h2 className="text-base font-semibold flex items-center gap-2">
          <FileText size={16} style={{ color: 'var(--accent-primary)' }} />
          {t('documents.inventory')}
        </h2>
        <div className="table-wrapper" tabIndex={0} role="region" aria-label="Document inventory">
          <table className="text-sm text-left">
            <thead>
              <tr className="border-b" style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-secondary)' }}>
                <th className="py-2.5 px-3 font-medium">Filename</th>
                <th className="py-2.5 px-3 font-medium">Type</th>
                <th className="py-2.5 px-3 font-medium">Pages / Chunks</th>
                <th className="py-2.5 px-3 font-medium">Language</th>
                <th className="py-2.5 px-3 font-medium">Quality</th>
                <th className="py-2.5 px-3 font-medium">SHA-256 Fingerprint</th>
              </tr>
            </thead>
            <tbody>
              {inv.documents.map((doc) => (
                <tr key={doc.document_id} className="border-b last:border-b-0" style={{ borderColor: 'var(--border-subtle)' }}>
                  <th className="py-3 px-3 font-semibold text-left">
                    <div>{doc.filename}</div>
                    <div className="text-xs font-normal" style={{ color: 'var(--text-secondary)' }}>
                      {doc.classification} • {doc.extracted_facts.length} facts
                    </div>
                  </th>
                  <td className="py-3 px-3 uppercase font-mono text-xs">{doc.source_type}</td>
                  <td className="py-3 px-3 font-mono text-xs">{doc.page_count}p / {doc.chunk_count}c</td>
                  <td className="py-3 px-3 uppercase text-xs">{doc.language}</td>
                  <td className="py-3 px-3 font-mono text-xs">{Math.round(doc.quality_score * 100)}%</td>
                  <td className="py-3 px-3 font-mono text-xs" style={{ color: 'var(--text-secondary)' }}>
                    {doc.content_hash.slice(0, 16)}…
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Groundability Matrix */}
      {ground && (
        <section className="surface-card p-5 space-y-4">
          <h2 className="text-base font-semibold">{t('documents.groundability')}</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {ground.topics.map((tp) => (
              <div key={tp.topic} className="surface-subtle p-4 space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-sm">{tp.topic}</span>
                  <StatusBadge status={tp.status} />
                </div>
                <p className="text-xs" style={{ color: 'var(--text-secondary)' }}>
                  {tp.notes}
                </p>
                {tp.supporting_documents.length > 0 && (
                  <div className="text-xs font-mono" style={{ color: 'var(--accent-primary)' }}>
                    Sources: {tp.supporting_documents.join(', ')}
                  </div>
                )}
                {tp.evidence_excerpt && (
                  <blockquote
                    className="text-xs p-2.5 rounded-lg border-l-2"
                    style={{
                      backgroundColor: 'var(--bg-surface)',
                      borderColor: 'var(--accent-secondary)',
                      color: 'var(--text-secondary)',
                    }}
                  >
                    “{tp.evidence_excerpt}”
                  </blockquote>
                )}
              </div>
            ))}
          </div>

          {ground.contradictions_detected.length > 0 && (
            <div className="p-4 rounded-xl space-y-1.5" style={{ backgroundColor: 'var(--status-warning-soft)' }}>
              <div className="flex items-center gap-2 text-sm font-semibold" style={{ color: 'var(--status-warning)' }}>
                <AlertTriangle size={16} />
                {t('documents.contradictions')}
              </div>
              {ground.contradictions_detected.map((c, idx) => (
                <p key={idx} className="text-xs">{c}</p>
              ))}
            </div>
          )}

          <div className="p-4 rounded-xl space-y-1.5" style={{ backgroundColor: 'var(--bg-surface-secondary)' }}>
            <div className="flex items-center gap-2 text-sm font-semibold">
              <ShieldAlert size={16} style={{ color: 'var(--accent-secondary)' }} />
              {t('documents.injections')}
            </div>
            {ground.prompt_injection_findings.length === 0 ? (
              <p className="text-xs" style={{ color: 'var(--text-secondary)' }}>
                Zero embedded prompt-injection patterns detected across all {inv.total_chunks} chunks. Untrusted-data isolation remains active.
              </p>
            ) : (
              ground.prompt_injection_findings.map((f, idx) => (
                <div key={idx} className="text-xs" style={{ color: 'var(--status-error)' }}>
                  [{f.severity.toUpperCase()}] {f.source}: {f.description} — {f.mitigation}
                </div>
              ))
            )}
          </div>
        </section>
      )}
    </div>
  )
}
