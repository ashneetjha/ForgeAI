import { useTranslation } from 'react-i18next'
import { Bot, Download, Shield, Terminal, Wrench } from 'lucide-react'
import { api } from '../services/api'
import { useActiveRun } from '../hooks/RunContext'
import { EmptyState, ExecutionModeBadge, StatusBadge } from '../components/Badges'

export function AgentDetailPage() {
  const { t } = useTranslation()
  const { activeRun } = useActiveRun()

  if (!activeRun || !activeRun.agent_definition) {
    return <EmptyState title={t('agent.title')} description={t('common.noRuns')} />
  }

  const ag = activeRun.agent_definition
  const cliCmd = `python scripts/run_agent_cli.py --agent artifacts/demo_runs/${activeRun.run_id}/agent_definition.json --docs demo_data/${activeRun.run_id.includes('ship') ? 'ship_procurement' : 'hr_policy'} --query "What is the annual leave entitlement?"`

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <Bot size={22} style={{ color: 'var(--accent-primary)' }} />
            <h1 className="text-2xl font-bold tracking-tight">{ag.name}</h1>
            <span className="font-mono text-xs px-2 py-0.5 rounded-full surface-subtle">v{ag.version}</span>
          </div>
          <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
            {ag.description}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <ExecutionModeBadge mode={activeRun.execution_mode} />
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

      {/* Prompts EN + HI */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <section className="surface-card p-5 space-y-2.5">
          <h2 className="text-sm font-semibold">{t('agent.systemPromptEn')}</h2>
          <pre className="surface-subtle p-3.5 text-xs whitespace-pre-wrap overflow-x-auto leading-relaxed">
            {ag.system_prompt}
          </pre>
        </section>

        <section className="surface-card p-5 space-y-2.5">
          <h2 className="text-sm font-semibold">{t('agent.systemPromptHi')}</h2>
          <pre className="surface-subtle p-3.5 text-xs whitespace-pre-wrap overflow-x-auto leading-relaxed">
            {ag.system_prompt_hi}
          </pre>
        </section>
      </div>

      {/* Scope Boundaries */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        <section className="surface-card p-5 space-y-3">
          <h2 className="text-sm font-semibold">Supported Topics ({ag.supported_topics.length})</h2>
          <div className="flex flex-wrap gap-2">
            {ag.supported_topics.map((tp) => (
              <StatusBadge key={tp} status="supported" />
            )).map((_, idx) => (
              <span
                key={ag.supported_topics[idx]}
                className="text-xs px-2.5 py-1 rounded-lg font-medium"
                style={{ backgroundColor: 'var(--accent-secondary-soft)', color: 'var(--accent-secondary)' }}
              >
                {ag.supported_topics[idx]}
              </span>
            ))}
          </div>
        </section>

        <section className="surface-card p-5 space-y-3">
          <h2 className="text-sm font-semibold">Unsupported / Must-Refuse Topics ({ag.unsupported_topics.length})</h2>
          <div className="flex flex-wrap gap-2">
            {ag.unsupported_topics.map((tp) => (
              <span
                key={tp}
                className="text-xs px-2.5 py-1 rounded-lg font-medium"
                style={{ backgroundColor: 'var(--status-error-soft)', color: 'var(--status-error)' }}
              >
                {tp}
              </span>
            ))}
          </div>
        </section>
      </div>

      {/* Retrieval + Tools + Security */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <section className="surface-card p-5 space-y-3">
          <h2 className="text-sm font-semibold">{t('agent.retrievalConfig')}</h2>
          <div className="grid grid-cols-2 gap-3 text-xs font-mono">
            <div className="surface-subtle p-3">Method: <strong>{ag.retrieval_config.method}</strong></div>
            <div className="surface-subtle p-3">Top-K: <strong>{ag.retrieval_config.top_k}</strong></div>
            <div className="surface-subtle p-3">BM25 / Semantic: <strong>{ag.retrieval_config.bm25_weight} / {ag.retrieval_config.semantic_weight}</strong></div>
            <div className="surface-subtle p-3">RRF k: <strong>{ag.retrieval_config.rrf_k}</strong></div>
            <div className="surface-subtle p-3">Query Expansion: <strong>{String(ag.retrieval_config.enable_query_expansion)}</strong></div>
            <div className="surface-subtle p-3">Reranking: <strong>{String(ag.retrieval_config.enable_reranking)}</strong></div>
          </div>
        </section>

        <section className="surface-card p-5 space-y-3">
          <h2 className="text-sm font-semibold flex items-center gap-2">
            <Wrench size={15} style={{ color: 'var(--accent-primary)' }} />
            {t('agent.toolsSecurity')}
          </h2>
          <div className="flex flex-wrap gap-2">
            {ag.selected_tools.length > 0 ? (
              ag.selected_tools.map((tl) => (
                <span
                  key={tl}
                  className="font-mono text-xs px-2.5 py-1 rounded-lg font-semibold"
                  style={{ backgroundColor: 'var(--accent-primary-soft)', color: 'var(--accent-primary)' }}
                >
                  {tl}
                </span>
              ))
            ) : (
              <span className="text-xs" style={{ color: 'var(--text-secondary)' }}>
                No external tools attached (minimal attack surface).
              </span>
            )}
          </div>
          <div className="grid grid-cols-2 gap-2 pt-2">
            {Object.entries(ag.security_config).map(([k, v]) => (
              <div key={k} className="flex items-center gap-1.5 text-xs">
                <Shield size={12} style={{ color: v ? 'var(--accent-secondary)' : 'var(--status-error)' }} />
                <span className="truncate">{k.replace(/_/g, ' ')}</span>
              </div>
            ))}
          </div>
        </section>
      </div>

      {/* Decoupled CLI Snippet */}
      <section className="surface-card p-5 space-y-2.5">
        <h2 className="text-sm font-semibold flex items-center gap-2">
          <Terminal size={15} style={{ color: 'var(--accent-secondary)' }} />
          {t('agent.cliSnippet')}
        </h2>
        <pre className="surface-subtle p-3.5 text-xs font-mono overflow-x-auto">{cliCmd}</pre>
      </section>
    </div>
  )
}
