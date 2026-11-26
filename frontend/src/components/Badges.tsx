import { useTranslation } from 'react-i18next'

export function ExecutionModeBadge({ mode }: { mode: string }) {
  const { t } = useTranslation()
  if (mode === 'real_local_ollama') {
    return (
      <span
        className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium"
        style={{ backgroundColor: 'var(--accent-secondary-soft)', color: 'var(--accent-secondary)' }}
      >
        <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: 'var(--accent-secondary)' }} />
        {t('common.realOllama')}
      </span>
    )
  }
  if (mode === 'real_remote_free') {
    return (
      <span
        className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium"
        style={{ backgroundColor: 'var(--accent-primary-soft)', color: 'var(--accent-primary)' }}
      >
        <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: 'var(--accent-primary)' }} />
        {t('common.realRemote')}
      </span>
    )
  }
  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium"
      style={{ backgroundColor: 'var(--status-warning-soft)', color: 'var(--status-warning)' }}
    >
      <span className="h-1.5 w-1.5 rounded-full" style={{ backgroundColor: 'var(--status-warning)' }} />
      {t('common.mockEngine')}
    </span>
  )
}

export function StatusBadge({ status }: { status: string }) {
  const normalized = status.toLowerCase()
  let bg = 'var(--bg-surface-secondary)'
  let color = 'var(--text-secondary)'
  if (['completed', 'passed', 'supported', 'approved', 'production_candidate', 'resolved', 'still_passing'].includes(normalized)) {
    bg = 'var(--accent-secondary-soft)'
    color = 'var(--accent-secondary)'
  } else if (['running', 'queued', 'revised', 'partially_supported', 'needs_review', 'waiting', 'awaiting_approval', 'modified', 'added'].includes(normalized)) {
    bg = 'var(--status-warning-soft)'
    color = 'var(--status-warning)'
  } else if (['failed', 'unsupported', 'contradictory', 'blocked', 'newly_broken', 'removed', 'stopped_budget'].includes(normalized)) {
    bg = 'var(--status-error-soft)'
    color = 'var(--status-error)'
  }
  return (
    <span
      className="inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium capitalize"
      style={{ backgroundColor: bg, color }}
    >
      {status.replace(/_/g, ' ')}
    </span>
  )
}

export function MetricCard({
  label,
  value,
  subtext,
  accent,
}: {
  label: string
  value: string | number
  subtext?: string
  accent?: 'primary' | 'secondary' | 'warning'
}) {
  const colorMap = {
    primary: 'var(--accent-primary)',
    secondary: 'var(--accent-secondary)',
    warning: 'var(--status-warning)',
  }
  return (
    <div className="surface-card p-4 flex flex-col gap-1 min-w-0">
      <span className="text-xs font-medium uppercase tracking-wide" style={{ color: 'var(--text-secondary)' }}>
        {label}
      </span>
      <span
        className="text-2xl font-bold tracking-tight truncate"
        style={{ color: accent ? colorMap[accent] : 'var(--text-primary)' }}
      >
        {value}
      </span>
      {subtext && (
        <span className="text-xs truncate" style={{ color: 'var(--text-secondary)' }}>
          {subtext}
        </span>
      )}
    </div>
  )
}

export function EmptyState({ title, description }: { title: string; description: string }) {
  return (
    <div className="surface-card p-8 text-center flex flex-col items-center gap-3">
      <svg width="64" height="64" viewBox="0 0 64 64" fill="none" aria-hidden="true">
        <rect x="8" y="12" width="48" height="40" rx="10" stroke="var(--border-subtle)" strokeWidth="2" />
        <circle cx="24" cy="30" r="4" fill="var(--accent-primary)" fillOpacity="0.4" />
        <circle cx="40" cy="30" r="4" fill="var(--accent-secondary)" fillOpacity="0.4" />
        <path d="M28 30H36M22 40H42" stroke="var(--text-secondary)" strokeWidth="2" strokeLinecap="round" />
      </svg>
      <h3 className="text-base font-semibold">{title}</h3>
      <p className="text-sm max-w-md" style={{ color: 'var(--text-secondary)' }}>
        {description}
      </p>
    </div>
  )
}
