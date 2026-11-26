import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { api } from '../services/api'
import { useTheme, type ThemePreference } from '../themes/ThemeContext'
import { ExecutionModeBadge, StatusBadge } from '../components/Badges'

export function SettingsPage() {
  const { t, i18n } = useTranslation()
  const { preference, theme, setPreference } = useTheme()

  const providersQuery = useQuery({ queryKey: ['providers'], queryFn: api.getProviders })
  const toolsQuery = useQuery({ queryKey: ['tools'], queryFn: api.getTools })

  const changeLang = (lang: 'en' | 'hi') => {
    void i18n.changeLanguage(lang)
    document.documentElement.lang = lang
    try {
      window.localStorage.setItem('forgeai_lang', lang)
    } catch {
      // ignore
    }
  }

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{t('settings.title')}</h1>
        <p className="text-sm mt-1" style={{ color: 'var(--text-secondary)' }}>
          {t('settings.subtitle')}
        </p>
      </div>

      {/* Appearance & Language */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        <section className="surface-card p-5 space-y-3">
          <h2 className="text-sm font-semibold">{t('settings.appearance')}</h2>
          <p className="text-xs" style={{ color: 'var(--text-secondary)' }}>
            Choose System (currently {theme}), Light, or Dark theme. Synchronized across tabs via color-scheme metadata.
          </p>
          <div className="flex gap-2">
            {(['system', 'light', 'dark'] as ThemePreference[]).map((opt) => (
              <button
                key={opt}
                type="button"
                onClick={() => setPreference(opt)}
                className="px-3.5 py-2 rounded-xl text-xs font-semibold capitalize border cursor-pointer"
                style={{
                  backgroundColor: preference === opt ? 'var(--accent-primary)' : 'var(--bg-surface-secondary)',
                  color: preference === opt ? '#FFFFFF' : 'var(--text-primary)',
                  borderColor: 'var(--border-subtle)',
                }}
              >
                {opt}
              </button>
            ))}
          </div>
        </section>

        <section className="surface-card p-5 space-y-3">
          <h2 className="text-sm font-semibold">{t('settings.languagePrefs')}</h2>
          <p className="text-xs" style={{ color: 'var(--text-secondary)' }}>
            Inter for English • Noto Sans Devanagari for हिन्दी • JetBrains Mono for telemetry & code.
          </p>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => changeLang('en')}
              className="px-4 py-2 rounded-xl text-xs font-semibold border cursor-pointer"
              style={{
                backgroundColor: i18n.language === 'en' ? 'var(--accent-primary)' : 'var(--bg-surface-secondary)',
                color: i18n.language === 'en' ? '#FFFFFF' : 'var(--text-primary)',
                borderColor: 'var(--border-subtle)',
              }}
            >
              English
            </button>
            <button
              type="button"
              onClick={() => changeLang('hi')}
              className="px-4 py-2 rounded-xl text-xs font-semibold border cursor-pointer"
              style={{
                backgroundColor: i18n.language === 'hi' ? 'var(--accent-primary)' : 'var(--bg-surface-secondary)',
                color: i18n.language === 'hi' ? '#FFFFFF' : 'var(--text-primary)',
                borderColor: 'var(--border-subtle)',
              }}
            >
              हिन्दी (Devanagari)
            </button>
          </div>
        </section>
      </div>

      {/* Zero-Cost Providers */}
      <section className="surface-card p-5 space-y-4">
        <h2 className="text-sm font-semibold">{t('settings.providerStatus')}</h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {(providersQuery.data || []).map((p) => (
            <div key={p.provider_id} className="surface-subtle p-4 space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-sm">{p.name}</span>
                <StatusBadge status={p.available ? 'completed' : 'failed'} />
              </div>
              <ExecutionModeBadge mode={p.execution_mode} />
              <p className="text-xs" style={{ color: 'var(--text-secondary)' }}>{p.notes}</p>
              <div className="text-[11px] font-mono">
                Models: {p.models.length > 0 ? p.models.join(', ') : 'None detected'}
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Allowlisted Tool Registry */}
      <section className="surface-card p-5 space-y-3">
        <h2 className="text-sm font-semibold">{t('settings.toolRegistry')}</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {(toolsQuery.data || []).map((tl) => (
            <div key={String(tl.name)} className="surface-subtle p-3.5 text-xs space-y-1">
              <div className="font-mono font-bold" style={{ color: 'var(--accent-primary)' }}>{String(tl.name)}</div>
              <p style={{ color: 'var(--text-secondary)' }}>{String(tl.description)}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  )
}
