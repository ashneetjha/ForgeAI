import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router-dom'
import { CheckCircle2, Save } from 'lucide-react'
import { api } from '../services/api'
import { useActiveRun } from '../hooks/RunContext'
import { EmptyState, StatusBadge } from '../components/Badges'

export function CheckpointPage() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { activeRun, refetchActiveRun, refetchRuns } = useActiveRun()
  const [mustAnswer, setMustAnswer] = useState('')
  const [mustRefuse, setMustRefuse] = useState('')
  const [assumptions, setAssumptions] = useState('')
  const [targetUsers, setTargetUsers] = useState('')
  const [tone, setTone] = useState('')
  const [note, setNote] = useState('')
  const [answers, setAnswers] = useState<Record<string, string>>({})
  const [busy, setBusy] = useState(false)
  const [feedback, setFeedback] = useState<string | null>(null)

  useEffect(() => {
    const req = activeRun?.requirements
    if (!req) return
    setMustAnswer(req.must_answer_topics.join('\n'))
    setMustRefuse(req.must_refuse_topics.join('\n'))
    setAssumptions(req.assumptions.join('\n'))
    setTargetUsers(req.target_users.join(', '))
    setTone(req.response_tone)
    setNote(activeRun.human_checkpoint?.reviewer_note || '')
    const initAns: Record<string, string> = {}
    req.unresolved_questions.forEach((q) => {
      initAns[q.id] = q.answered_value || q.default_assumption
    })
    setAnswers(initAns)
  }, [activeRun?.run_id, activeRun?.requirements?.version])

  if (!activeRun || !activeRun.requirements) {
    return <EmptyState title={t('checkpoint.title')} description={t('common.noRuns')} />
  }

  const req = activeRun.requirements
  const cp = activeRun.human_checkpoint

  const splitLines = (s: string) => s.split('\n').map((x) => x.trim()).filter(Boolean)

  const handleRevise = async () => {
    setBusy(true)
    setFeedback(null)
    try {
      await api.reviseRequirements(activeRun.run_id, {
        must_answer_topics: splitLines(mustAnswer),
        must_refuse_topics: splitLines(mustRefuse),
        assumptions: splitLines(assumptions),
        target_users: targetUsers.split(',').map((x) => x.trim()).filter(Boolean),
        response_tone: tone,
        reviewer_note: note,
      })
      refetchActiveRun()
      setFeedback('Revision saved. Original generated requirements remain preserved in the audit trail.')
    } catch (e) {
      setFeedback(e instanceof Error ? e.message : 'Failed to save revision')
    } finally {
      setBusy(false)
    }
  }

  const handleApprove = async () => {
    setBusy(true)
    setFeedback(null)
    try {
      const updated = {
        ...req,
        must_answer_topics: splitLines(mustAnswer),
        must_refuse_topics: splitLines(mustRefuse),
        assumptions: splitLines(assumptions),
        target_users: targetUsers.split(',').map((x) => x.trim()).filter(Boolean),
        response_tone: tone,
      }
      await api.approveRequirements(activeRun.run_id, {
        approved_requirements: updated,
        reviewer_note: note || 'Approved via Human Checkpoint UI',
        question_answers: answers,
      })
      refetchActiveRun()
      refetchRuns()
      navigate('/monitor')
    } catch (e) {
      setFeedback(e instanceof Error ? e.message : 'Failed to approve')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{t('checkpoint.title')}</h1>
          <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
            {t('checkpoint.subtitle')}
          </p>
        </div>
        {cp && <StatusBadge status={cp.status} />}
      </div>

      {/* Editable Requirements Form */}
      <div className="surface-card p-6 space-y-5">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="space-y-1.5">
            <label className="text-xs font-semibold uppercase" style={{ color: 'var(--text-secondary)' }}>
              {t('checkpoint.mustAnswer')}
            </label>
            <textarea
              rows={5}
              value={mustAnswer}
              onChange={(e) => setMustAnswer(e.target.value)}
              className="w-full rounded-xl p-3 text-sm border font-mono"
              style={{ backgroundColor: 'var(--bg-surface-secondary)', borderColor: 'var(--border-subtle)' }}
            />
          </div>
          <div className="space-y-1.5">
            <label className="text-xs font-semibold uppercase" style={{ color: 'var(--text-secondary)' }}>
              {t('checkpoint.mustRefuse')}
            </label>
            <textarea
              rows={5}
              value={mustRefuse}
              onChange={(e) => setMustRefuse(e.target.value)}
              className="w-full rounded-xl p-3 text-sm border font-mono"
              style={{ backgroundColor: 'var(--bg-surface-secondary)', borderColor: 'var(--border-subtle)' }}
            />
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="space-y-1.5">
            <label className="text-xs font-semibold uppercase" style={{ color: 'var(--text-secondary)' }}>
              {t('checkpoint.targetUsers')}
            </label>
            <input
              type="text"
              value={targetUsers}
              onChange={(e) => setTargetUsers(e.target.value)}
              className="w-full rounded-xl p-2.5 text-sm border"
              style={{ backgroundColor: 'var(--bg-surface-secondary)', borderColor: 'var(--border-subtle)' }}
            />
          </div>
          <div className="space-y-1.5">
            <label className="text-xs font-semibold uppercase" style={{ color: 'var(--text-secondary)' }}>
              {t('checkpoint.tone')}
            </label>
            <input
              type="text"
              value={tone}
              onChange={(e) => setTone(e.target.value)}
              className="w-full rounded-xl p-2.5 text-sm border"
              style={{ backgroundColor: 'var(--bg-surface-secondary)', borderColor: 'var(--border-subtle)' }}
            />
          </div>
        </div>

        <div className="space-y-1.5">
          <label className="text-xs font-semibold uppercase" style={{ color: 'var(--text-secondary)' }}>
            {t('checkpoint.assumptions')}
          </label>
          <textarea
            rows={3}
            value={assumptions}
            onChange={(e) => setAssumptions(e.target.value)}
            className="w-full rounded-xl p-3 text-sm border"
            style={{ backgroundColor: 'var(--bg-surface-secondary)', borderColor: 'var(--border-subtle)' }}
          />
        </div>

        {/* Clarifying Questions (<=5) */}
        {req.unresolved_questions.length > 0 && (
          <div className="space-y-2.5">
            <h3 className="text-xs font-semibold uppercase" style={{ color: 'var(--text-secondary)' }}>
              Agent A Clarifying Questions ({req.unresolved_questions.length}/5)
            </h3>
            {req.unresolved_questions.map((q) => (
              <div key={q.id} className="surface-subtle p-3 space-y-1.5">
                <p className="text-sm font-medium">{q.question}</p>
                {q.question_hi && (
                  <p className="text-xs" style={{ color: 'var(--text-secondary)' }}>{q.question_hi}</p>
                )}
                <input
                  type="text"
                  value={answers[q.id] || ''}
                  onChange={(e) => setAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))}
                  className="w-full rounded-lg px-3 py-1.5 text-xs border"
                  style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-subtle)' }}
                />
              </div>
            ))}
          </div>
        )}

        <div className="space-y-1.5">
          <label className="text-xs font-semibold uppercase" style={{ color: 'var(--text-secondary)' }}>
            {t('checkpoint.reviewerNote')}
          </label>
          <input
            type="text"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            className="w-full rounded-xl p-2.5 text-sm border"
            style={{ backgroundColor: 'var(--bg-surface-secondary)', borderColor: 'var(--border-subtle)' }}
          />
        </div>

        {feedback && (
          <div className="p-3 rounded-xl text-xs font-medium" style={{ backgroundColor: 'var(--accent-secondary-soft)', color: 'var(--accent-secondary)' }}>
            {feedback}
          </div>
        )}

        <div className="flex flex-wrap justify-end gap-3">
          <button
            type="button"
            disabled={busy}
            onClick={handleRevise}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-sm font-semibold border cursor-pointer"
            style={{ backgroundColor: 'var(--bg-surface-secondary)', borderColor: 'var(--border-subtle)' }}
          >
            <Save size={15} />
            {t('checkpoint.saveRevision')}
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={handleApprove}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl text-sm font-semibold text-white cursor-pointer"
            style={{ backgroundColor: 'var(--accent-primary)' }}
          >
            <CheckCircle2 size={15} />
            {t('checkpoint.approveResume')}
          </button>
        </div>
      </div>

      {/* Original vs Approved Diff Audit Trail */}
      {cp && (
        <section className="surface-card p-5 space-y-3">
          <h2 className="text-base font-semibold">{t('checkpoint.originalVsApproved')}</h2>
          <p className="text-xs" style={{ color: 'var(--text-secondary)' }}>
            Mode: <span className="font-mono">{cp.mode}</span> • Status: <span className="font-mono">{cp.status}</span> • Note: {cp.reviewer_note}
          </p>
          {cp.human_edits.length > 0 ? (
            <ul className="space-y-1.5 font-mono text-xs">
              {cp.human_edits.map((ed, i) => (
                <li key={i} className="p-2 rounded-lg" style={{ backgroundColor: 'var(--accent-primary-soft)', color: 'var(--accent-primary)' }}>
                  • {ed}
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-xs" style={{ color: 'var(--text-secondary)' }}>
              No manual modifications recorded — original Agent A requirements preserved verbatim.
            </p>
          )}
        </section>
      )}
    </div>
  )
}
