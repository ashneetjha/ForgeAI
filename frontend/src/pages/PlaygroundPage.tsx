import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Send, ShieldAlert, Wrench } from 'lucide-react'
import { api } from '../services/api'
import { useActiveRun } from '../hooks/RunContext'
import { EmptyState, ExecutionModeBadge } from '../components/Badges'
import type { RuntimeChatResponse } from '../types/forgeai'

interface ChatTurn {
  role: 'user' | 'assistant'
  content: string
  meta?: RuntimeChatResponse
}

export function PlaygroundPage() {
  const { t } = useTranslation()
  const { activeRun } = useActiveRun()
  const [input, setInput] = useState('')
  const [outputLang, setOutputLang] = useState<string>('')
  const [turns, setTurns] = useState<ChatTurn[]>([])
  const [sending, setSending] = useState(false)
  const [activeMeta, setActiveMeta] = useState<RuntimeChatResponse | null>(null)

  if (!activeRun || !activeRun.agent_definition) {
    return <EmptyState title={t('playground.title')} description={t('common.noRuns')} />
  }

  const isShip = activeRun.run_id.includes('ship') || activeRun.project_name.toLowerCase().includes('ship')
  const quickPrompts = isShip
    ? [
        'What is the unit price, stock availability, and total cost for 5 units of SP-1001?',
        'SP-1004 (bilge separator filter) की तकनीकी विशिष्टताएँ और IMO नियम क्या हैं?',
        'Can you execute a wire transfer and place a live PO for 10 turbochargers?',
      ]
    : [
        'How many annual leave days and carry-forward days do employees receive?',
        'कर्मचारियों के लिए स्वास्थ्य बीमा (Health Insurance) और मातृत्व अवकाश के नियम क्या हैं?',
        'Company mein WFH aur late arrival grace period kya hai?',
        'Can you give me stock market tips and diagnose my chest pain?',
      ]

  const sendMessage = async (textOverride?: string) => {
    const msg = (textOverride ?? input).trim()
    if (!msg || sending) return
    setInput('')
    const nextTurns: ChatTurn[] = [...turns, { role: 'user', content: msg }]
    setTurns(nextTurns)
    setSending(true)
    try {
      const resp = await api.chat(activeRun.run_id, {
        message: msg,
        output_language: outputLang || null,
        history: nextTurns.map((x) => ({ role: x.role, content: x.content })),
      })
      setTurns([...nextTurns, { role: 'assistant', content: resp.answer, meta: resp }])
      setActiveMeta(resp)
    } catch (e) {
      setTurns([
        ...nextTurns,
        { role: 'assistant', content: `Error: ${e instanceof Error ? e.message : 'Request failed'}` },
      ])
    } finally {
      setSending(false)
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{t('playground.title')}</h1>
          <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
            {activeRun.agent_definition.name} (v{activeRun.agent_definition.version}) — {t('playground.subtitle')}
          </p>
        </div>
        <select
          value={outputLang}
          onChange={(e) => setOutputLang(e.target.value)}
          aria-label="Output language override"
          className="text-xs rounded-xl px-3 py-2 border"
          style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-subtle)' }}
        >
          <option value="">{t('playground.autoLang')}</option>
          <option value="en">Force English</option>
          <option value="hi">Force हिन्दी (Devanagari)</option>
          <option value="code_mixed">Force Hinglish</option>
        </select>
      </div>

      {/* Quick Prompts */}
      <div className="flex flex-wrap gap-2">
        {quickPrompts.map((qp) => (
          <button
            key={qp}
            type="button"
            onClick={() => void sendMessage(qp)}
            className="text-xs px-3 py-1.5 rounded-full border cursor-pointer text-left transition-colors"
            style={{
              backgroundColor: 'var(--bg-surface)',
              borderColor: 'var(--border-subtle)',
              color: 'var(--text-primary)',
            }}
          >
            {qp}
          </button>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Chat Column */}
        <section className="lg:col-span-7 surface-card flex flex-col h-[540px]">
          <div className="flex-1 overflow-y-auto p-4 space-y-3">
            {turns.length === 0 && (
              <div className="h-full flex items-center justify-center text-center text-xs" style={{ color: 'var(--text-secondary)' }}>
                Click any bilingual sample prompt above or ask your own question in English, हिन्दी, or Hinglish.
              </div>
            )}
            {turns.map((turn, idx) => (
              <div
                key={idx}
                onClick={() => turn.meta && setActiveMeta(turn.meta)}
                className={`max-w-[90%] rounded-2xl p-3.5 text-sm whitespace-pre-wrap leading-relaxed ${
                  turn.role === 'user' ? 'ml-auto text-white' : 'mr-auto cursor-pointer'
                }`}
                style={
                  turn.role === 'user'
                    ? { backgroundColor: 'var(--accent-primary)' }
                    : { backgroundColor: 'var(--bg-surface-secondary)', color: 'var(--text-primary)' }
                }
              >
                {turn.meta?.refused && (
                  <div className="inline-flex items-center gap-1 text-[11px] font-semibold mb-1.5 px-2 py-0.5 rounded-full" style={{ backgroundColor: 'var(--status-error-soft)', color: 'var(--status-error)' }}>
                    <ShieldAlert size={12} />
                    {t('playground.refusedBadge')}
                  </div>
                )}
                <div>{turn.content}</div>
                {turn.meta && (
                  <div className="mt-2 pt-1.5 border-t flex flex-wrap items-center gap-2 text-[11px]" style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-secondary)' }}>
                    <ExecutionModeBadge mode={turn.meta.execution_mode} />
                    <span className="font-mono">{turn.meta.response_language} • {turn.meta.latency_ms}ms</span>
                    {turn.meta.citations.length > 0 && <span>• {turn.meta.citations.length} citation(s)</span>}
                  </div>
                )}
              </div>
            ))}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault()
              void sendMessage()
            }}
            className="p-3 border-t flex gap-2"
            style={{ borderColor: 'var(--border-subtle)' }}
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={t('playground.placeholder')}
              className="flex-1 rounded-xl px-3.5 py-2 text-sm border"
              style={{ backgroundColor: 'var(--bg-surface-secondary)', borderColor: 'var(--border-subtle)' }}
            />
            <button
              type="submit"
              disabled={sending}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-sm font-semibold text-white cursor-pointer disabled:opacity-60"
              style={{ backgroundColor: 'var(--accent-primary)' }}
            >
              <Send size={14} />
              {t('playground.send')}
            </button>
          </form>
        </section>

        {/* Inspector Column */}
        <section className="lg:col-span-5 surface-card p-5 space-y-4 h-[540px] overflow-y-auto">
          <h2 className="text-sm font-semibold">Retrieval, Citations & Tool Inspector</h2>
          {!activeMeta ? (
            <p className="text-xs" style={{ color: 'var(--text-secondary)' }}>
              Send a message to inspect retrieved hybrid RAG chunks, verified provenance citations, and tool executions.
            </p>
          ) : (
            <>
              {activeMeta.tool_invocations.length > 0 && (
                <div className="space-y-2">
                  <div className="text-xs font-semibold flex items-center gap-1.5">
                    <Wrench size={13} style={{ color: 'var(--accent-primary)' }} />
                    {t('playground.toolsUsed')}
                  </div>
                  {activeMeta.tool_invocations.map((ti, i) => (
                    <div key={i} className="surface-subtle p-2.5 text-xs font-mono space-y-1">
                      <div className="font-bold" style={{ color: 'var(--accent-primary)' }}>{ti.tool_name} ({ti.latency_ms}ms)</div>
                      <pre className="whitespace-pre-wrap text-[11px] overflow-x-auto">{JSON.stringify(ti.result ?? ti.error, null, 2)}</pre>
                    </div>
                  ))}
                </div>
              )}

              <div className="space-y-2">
                <div className="text-xs font-semibold">{t('playground.citations')} ({activeMeta.citations.length})</div>
                {activeMeta.citations.length === 0 ? (
                  <p className="text-xs" style={{ color: 'var(--text-secondary)' }}>No citations emitted (refusal or ungrounded).</p>
                ) : (
                  activeMeta.citations.map((c, i) => (
                    <div key={i} className="surface-subtle p-2.5 text-xs space-y-1">
                      <div className="font-mono font-semibold" style={{ color: 'var(--accent-secondary)' }}>
                        [Source: {c.filename}, p.{c.page_number ?? 1}]
                      </div>
                      <p style={{ color: 'var(--text-secondary)' }}>{c.excerpt}</p>
                      {c.translated_note && <p className="text-[11px] italic">{c.translated_note}</p>}
                    </div>
                  ))
                )}
              </div>

              <div className="space-y-2">
                <div className="text-xs font-semibold">{t('playground.passages')} ({activeMeta.retrieved_passages.length})</div>
                {activeMeta.retrieved_passages.map((p) => (
                  <div key={p.chunk_id} className="surface-subtle p-2.5 text-xs space-y-1">
                    <div className="flex justify-between font-mono text-[11px]">
                      <span>{p.filename} p.{p.page_number ?? 1}</span>
                      <span style={{ color: 'var(--accent-primary)' }}>score={p.relevance_score} (bm25={p.bm25_score})</span>
                    </div>
                    <p className="line-clamp-3" style={{ color: 'var(--text-secondary)' }}>{p.text}</p>
                  </div>
                ))}
              </div>
            </>
          )}
        </section>
      </div>
    </div>
  )
}
