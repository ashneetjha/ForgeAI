import React, { useState } from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import {
  Activity,
  Bot,
  CheckCircle2,
  ClipboardCheck,
  FileSearch,
  GitCompare,
  History,
  Languages,
  LayoutDashboard,
  Menu,
  MessageSquare,
  Moon,
  PlusCircle,
  Scale,
  Settings,
  ShieldCheck,
  Sun,
  TrendingUp,
  Trophy,
  X,
} from 'lucide-react'
import { BrandLogo } from '../components/BrandLogo'
import { useTheme } from '../themes/ThemeContext'
import { useActiveRun } from '../hooks/RunContext'

const NAV_ITEMS = [
  { to: '/', key: 'nav.overview', icon: LayoutDashboard },
  { to: '/wizard', key: 'nav.wizard', icon: PlusCircle },
  { to: '/documents', key: 'nav.documents', icon: FileSearch },
  { to: '/monitor', key: 'nav.monitor', icon: Activity },
  { to: '/checkpoint', key: 'nav.checkpoint', icon: CheckCircle2 },
  { to: '/agent', key: 'nav.agent', icon: Bot },
  { to: '/tournament', key: 'nav.tournament', icon: Trophy },
  { to: '/evaluation', key: 'nav.evaluation', icon: ClipboardCheck },
  { to: '/optimization', key: 'nav.optimization', icon: TrendingUp },
  { to: '/baseline', key: 'nav.baseline', icon: Scale },
  { to: '/regression', key: 'nav.regression', icon: GitCompare },
  { to: '/playground', key: 'nav.playground', icon: MessageSquare },
  { to: '/trace', key: 'nav.trace', icon: History },
  { to: '/reports', key: 'nav.reports', icon: ShieldCheck },
  { to: '/settings', key: 'nav.settings', icon: Settings },
]

export function AppShell({ children }: { children: React.ReactNode }) {
  const { t, i18n } = useTranslation()
  const { theme, toggleTheme } = useTheme()
  const { runs, activeRunId, setActiveRunId } = useActiveRun()
  const [mobileOpen, setMobileOpen] = useState(false)
  const location = useLocation()

  const toggleLanguage = () => {
    const next = i18n.language === 'hi' ? 'en' : 'hi'
    void i18n.changeLanguage(next)
    document.documentElement.lang = next
    try {
      window.localStorage.setItem('forgeai_lang', next)
    } catch {
      // ignore
    }
  }

  const sidebarContent = (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between px-4 py-4 border-b" style={{ borderColor: 'var(--border-subtle)' }}>
        <div className="flex items-center gap-2.5 min-w-0">
          <BrandLogo size={34} />
          <div className="min-w-0">
            <div className="font-bold text-base tracking-tight truncate">{t('brand.name')}</div>
            <div className="text-[11px] truncate" style={{ color: 'var(--text-secondary)' }}>
              {t('brand.tagline')}
            </div>
          </div>
        </div>
        <button
          type="button"
          className="lg:hidden p-1.5 rounded-lg"
          onClick={() => setMobileOpen(false)}
          aria-label="Close navigation"
        >
          <X size={18} />
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-3 space-y-0.5" aria-label="Primary navigation">
        {NAV_ITEMS.map(({ to, key, icon: Icon }) => {
          const isActive = location.pathname === to
          return (
            <NavLink
              key={to}
              to={to}
              onClick={() => setMobileOpen(false)}
              className="flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm font-medium transition-colors"
              style={{
                backgroundColor: isActive ? 'var(--accent-primary-soft)' : 'transparent',
                color: isActive ? 'var(--accent-primary)' : 'var(--text-secondary)',
              }}
            >
              <Icon size={16} className="shrink-0" />
              <span className="truncate">{t(key)}</span>
            </NavLink>
          )
        })}
      </nav>

      <div className="p-3 border-t text-xs" style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-secondary)' }}>
        <div
          className="rounded-lg px-3 py-2 flex items-center gap-2"
          style={{ backgroundColor: 'var(--accent-secondary-soft)', color: 'var(--accent-secondary)' }}
        >
          <ShieldCheck size={14} className="shrink-0" />
          <span className="font-medium truncate">{t('brand.zeroCost')}</span>
        </div>
      </div>
    </div>
  )

  return (
    <div className="min-h-screen flex">
      {/* Desktop Sidebar */}
      <aside
        className="hidden lg:flex lg:w-64 lg:flex-col lg:fixed lg:inset-y-0 border-r z-20"
        style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-subtle)' }}
      >
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 lg:hidden flex">
          <div className="fixed inset-0 bg-black/45" onClick={() => setMobileOpen(false)} aria-hidden="true" />
          <aside
            className="relative w-72 max-w-[85vw] h-full border-r z-50"
            style={{ backgroundColor: 'var(--bg-surface)', borderColor: 'var(--border-subtle)' }}
          >
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main Column */}
      <div className="flex-1 lg:pl-64 flex flex-col min-w-0">
        <header
          className="sticky top-0 z-10 border-b backdrop-blur-md px-4 sm:px-6 py-3 flex flex-wrap items-center justify-between gap-3"
          style={{
            backgroundColor: 'color-mix(in srgb, var(--bg-surface) 88%, transparent)',
            borderColor: 'var(--border-subtle)',
          }}
        >
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              className="lg:hidden p-2 rounded-lg border"
              style={{ borderColor: 'var(--border-subtle)' }}
              onClick={() => setMobileOpen(true)}
              aria-label="Open menu"
            >
              <Menu size={18} />
            </button>
            <div className="flex items-center gap-2 min-w-0">
              <label htmlFor="active-run-select" className="text-xs font-medium hidden sm:inline" style={{ color: 'var(--text-secondary)' }}>
                {t('common.activeRun')}:
              </label>
              <select
                id="active-run-select"
                value={activeRunId || ''}
                onChange={(e) => setActiveRunId(e.target.value)}
                className="text-xs sm:text-sm rounded-lg px-2.5 py-1.5 border max-w-[200px] sm:max-w-[280px] truncate"
                style={{
                  backgroundColor: 'var(--bg-surface-secondary)',
                  borderColor: 'var(--border-subtle)',
                  color: 'var(--text-primary)',
                }}
              >
                {runs.length === 0 ? (
                  <option value="">{t('common.selectRun')}</option>
                ) : (
                  runs.map((r) => (
                    <option key={r.run_id} value={r.run_id}>
                      {r.project_name} ({r.final_score !== null ? `${Math.round(r.final_score * 100)}%` : r.status})
                    </option>
                  ))
                )}
              </select>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={toggleLanguage}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border cursor-pointer transition-colors"
              style={{
                backgroundColor: 'var(--bg-surface-secondary)',
                borderColor: 'var(--border-subtle)',
                color: 'var(--text-primary)',
              }}
              aria-label="Switch language between English and Hindi"
            >
              <Languages size={14} style={{ color: 'var(--accent-primary)' }} />
              <span>{i18n.language === 'hi' ? 'English' : 'हिन्दी'}</span>
            </button>

            <button
              type="button"
              onClick={toggleTheme}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border cursor-pointer transition-colors"
              style={{
                backgroundColor: 'var(--bg-surface-secondary)',
                borderColor: 'var(--border-subtle)',
                color: 'var(--text-primary)',
              }}
              aria-label={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}
            >
              {theme === 'dark' ? (
                <>
                  <Sun size={14} style={{ color: 'var(--status-warning)' }} />
                  <span className="hidden sm:inline">{t('common.lightMode')}</span>
                </>
              ) : (
                <>
                  <Moon size={14} style={{ color: 'var(--accent-primary)' }} />
                  <span className="hidden sm:inline">{t('common.darkMode')}</span>
                </>
              )}
            </button>
          </div>
        </header>

        <main className="flex-1 px-4 sm:px-6 lg:px-8 py-6 max-w-[1440px] w-full mx-auto min-w-0">
          {children}
        </main>
      </div>
    </div>
  )
}
