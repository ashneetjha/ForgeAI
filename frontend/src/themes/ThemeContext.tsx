import React, { createContext, useContext, useEffect, useState } from 'react'

export type ThemePreference = 'system' | 'light' | 'dark'
export type ResolvedTheme = 'light' | 'dark'

interface ThemeContextValue {
  preference: ThemePreference
  theme: ResolvedTheme
  setPreference: (pref: ThemePreference) => void
  toggleTheme: () => void
}

const STORAGE_KEY = 'forgeai-color-scheme'

const ThemeContext = createContext<ThemeContextValue>({
  preference: 'system',
  theme: 'light',
  setPreference: () => {},
  toggleTheme: () => {},
})

function getSystemScheme(): ResolvedTheme {
  if (typeof window === 'undefined' || !window.matchMedia) return 'light'
  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

function readStoredPreference(): ThemePreference {
  if (typeof window === 'undefined') return 'system'
  try {
    const val = window.localStorage.getItem(STORAGE_KEY)
    if (val === 'light' || val === 'dark') return val
  } catch {
    // Storage blocked
  }
  return 'system'
}

function applyScheme(pref: ThemePreference) {
  if (typeof document === 'undefined') return
  const meta = document.querySelector<HTMLMetaElement>('meta[name="color-scheme"]')
  if (pref === 'system') {
    if (meta) meta.content = 'light dark'
    document.documentElement.removeAttribute('data-theme')
  } else {
    if (meta) meta.content = pref
    document.documentElement.setAttribute('data-theme', pref)
  }
}

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const [preference, setPrefState] = useState<ThemePreference>(readStoredPreference)
  const [systemScheme, setSystemScheme] = useState<ResolvedTheme>(getSystemScheme)

  const theme: ResolvedTheme = preference === 'system' ? systemScheme : preference

  useEffect(() => {
    applyScheme(preference)
    try {
      if (preference === 'system') {
        window.localStorage.removeItem(STORAGE_KEY)
      } else {
        window.localStorage.setItem(STORAGE_KEY, preference)
      }
    } catch {
      // Storage blocked
    }
  }, [preference])

  useEffect(() => {
    if (typeof window === 'undefined' || !window.matchMedia) return
    const mq = window.matchMedia('(prefers-color-scheme: dark)')
    const onChange = (e: MediaQueryListEvent) => setSystemScheme(e.matches ? 'dark' : 'light')
    mq.addEventListener?.('change', onChange)
    const onStorage = (e: StorageEvent) => {
      if (e.key === STORAGE_KEY) setPrefState(readStoredPreference())
    }
    window.addEventListener('storage', onStorage)
    return () => {
      mq.removeEventListener?.('change', onChange)
      window.removeEventListener('storage', onStorage)
    }
  }, [])

  const setPreference = (pref: ThemePreference) => setPrefState(pref)

  const toggleTheme = () => {
    const target: ResolvedTheme = theme === 'dark' ? 'light' : 'dark'
    if (target === systemScheme) {
      setPrefState('system')
    } else {
      setPrefState(target)
    }
  }

  return (
    <ThemeContext.Provider value={{ preference, theme, setPreference, toggleTheme }}>
      {children}
    </ThemeContext.Provider>
  )
}

export const useTheme = () => useContext(ThemeContext)
