import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Activity, Radio } from 'lucide-react'
import { api } from '../services/api'
import { useActiveRun } from '../hooks/RunContext'
import { EmptyState, ExecutionModeBadge, StatusBadge } from '../components/Badges'

export function MonitorPage() {
  const { t } = useTranslation()
  const { activeRun, activeRunId, refetchActiveRun } = useActiveRun()
  const [liveEvents, setLiveEvents] = useState<Array<{ event: string; timestamp: string; summary: string }>>([])
  const [connected, setConnected] = useState(false)

  useEffect(() => {
    if (!activeRunId) return
    setLiveEvents([])
    const es = new EventSource(api.eventsUrl(activeRunId))
    es.onopen = () => setConnected(true)
    const push = (evName: string) => (e: MessageEvent) => {
      try {
        const parsed = JSON.parse(e.data)
        const summary = parsed?.data?.summary || parsed?.status || parsed?.event || evName
        setLiveEvents((prev) => [...prev.slice(-24), { event: evName, timestamp: parsed.timestamp || new Date().toISOString(), summary }])
        refetchActiveRun()
      } catch {
        // ignore parse errors
      }
    }
    es.addEventListener('snapshot', push('snapshot'))
    es.addEventListener('stage_started', push('stage_started'))
    es.addEventListener('stage_completed', push('stage_completed'))
    es.addEventListener('optimization_iteration', push('optimization_iteration'))
    es.addEventListener('run_completed', (e) => {
      push('run_completed')(e as MessageEvent)
      es.close()
      setConnected(false)
    })
    es.onerror = () => setConnected(false)
    return () => {
      es.close()
      setConnected(false)
    }
  }, [activeRunId])

  if (!activeRun) {
    return <EmptyState title={t('monitor.title')} description={t('common.noRuns')} />
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{t('monitor.title')}</h1>
          <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
            {t('monitor.subtitle')}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <ExecutionModeBadge mode={activeRun.execution_mode} />
          <span
            className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium"
            style={{
              backgroundColor: connected ? 'var(--accent-secondary-soft)' : 'var(--bg-surface-secondary)',
              color: connected ? 'var(--accent-secondary)' : 'var(--text-secondary)',
            }}
          >
            <Radio size={12} />
            {t('monitor.streamStatus')}: {connected ? 'Live' : activeRun.status}
          </span>
        </div>
      </div>

      {/* Stage Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {activeRun.stages.map((st, idx) => (
          <div key={st.stage_id} className="surface-card p-4 space-y-2.5">
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <div className="text-xs font-mono" style={{ color: 'var(--text-secondary)' }}>
                  #{idx + 1} • {st.agent_id.toUpperCase()}
                </div>
                <div className="font-semibold text-sm truncate">{st.agent_name}</div>
              </div>
              <StatusBadge status={st.status} />
            </div>
            <p className="text-xs min-h-[32px]" style={{ color: 'var(--text-secondary)' }}>
              {st.output_summary || st.input_summary || 'Pending execution'}
            </p>
            <div className="flex items-center justify-between text-[11px] font-mono pt-1 border-t" style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-secondary)' }}>
              <span>{st.stage_id}</span>
              <span>{st.duration_ms ? `${(st.duration_ms / 1000).toFixed(2)}s` : '—'}</span>
            </div>
            {st.error && (
              <div className="text-xs p-2 rounded-lg" style={{ backgroundColor: 'var(--status-error-soft)', color: 'var(--status-error)' }}>
                {st.error}
              </div>
            )}
          </div>
        ))}
      </div>

      {/* Live SSE Log */}
      <section className="surface-card p-5 space-y-3">
        <h2 className="text-sm font-semibold flex items-center gap-2">
          <Activity size={15} style={{ color: 'var(--accent-primary)' }} />
          Real-Time SSE Event Stream
        </h2>
        <div className="surface-subtle p-3 max-h-56 overflow-y-auto font-mono text-xs space-y-1.5">
          {liveEvents.length === 0 ? (
            <div style={{ color: 'var(--text-secondary)' }}>
              Snapshot synchronized for run {activeRun.run_id} ({activeRun.status}).
            </div>
          ) : (
            liveEvents.map((ev, i) => (
              <div key={i} className="flex gap-2">
                <span style={{ color: 'var(--accent-primary)' }}>[{ev.event}]</span>
                <span className="truncate">{ev.summary}</span>
              </div>
            ))
          )}
        </div>
      </section>
    </div>
  )
}
