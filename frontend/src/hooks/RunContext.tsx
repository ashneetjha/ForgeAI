import React, { createContext, useContext, useEffect, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api } from '../services/api'
import type { FactoryRunState, RunSummary } from '../types/forgeai'

interface RunContextValue {
  runs: RunSummary[]
  runsLoading: boolean
  activeRunId: string | null
  setActiveRunId: (id: string) => void
  activeRun: FactoryRunState | undefined
  activeRunLoading: boolean
  refetchRuns: () => void
  refetchActiveRun: () => void
}

const RunContext = createContext<RunContextValue>({
  runs: [],
  runsLoading: false,
  activeRunId: null,
  setActiveRunId: () => {},
  activeRun: undefined,
  activeRunLoading: false,
  refetchRuns: () => {},
  refetchActiveRun: () => {},
})

export function RunProvider({ children }: { children: React.ReactNode }) {
  const [activeRunId, setActiveRunIdState] = useState<string | null>(() => {
    try {
      return window.localStorage.getItem('forgeai_active_run')
    } catch {
      return null
    }
  })

  const runsQuery = useQuery({
    queryKey: ['runs'],
    queryFn: api.listRuns,
    refetchInterval: 8000,
  })

  const runs = runsQuery.data || []

  useEffect(() => {
    if (!runs.length) return
    const exists = activeRunId && runs.some((r) => r.run_id === activeRunId)
    if (!exists) {
      const preferred = runs.find((r) => r.run_id === 'hr_policy_demo') || runs[0]
      setActiveRunIdState(preferred.run_id)
    }
  }, [runs, activeRunId])

  const setActiveRunId = (id: string) => {
    setActiveRunIdState(id)
    try {
      window.localStorage.setItem('forgeai_active_run', id)
    } catch {
      // ignore
    }
  }

  const activeRunQuery = useQuery({
    queryKey: ['run', activeRunId],
    queryFn: () => api.getRun(activeRunId!),
    enabled: Boolean(activeRunId),
    refetchInterval: (q) => {
      const st = q.state.data?.status
      return st === 'running' || st === 'queued' ? 2000 : false
    },
  })

  return (
    <RunContext.Provider
      value={{
        runs,
        runsLoading: runsQuery.isLoading,
        activeRunId,
        setActiveRunId,
        activeRun: activeRunQuery.data,
        activeRunLoading: activeRunQuery.isLoading,
        refetchRuns: () => void runsQuery.refetch(),
        refetchActiveRun: () => void activeRunQuery.refetch(),
      }}
    >
      {children}
    </RunContext.Provider>
  )
}

export const useActiveRun = () => useContext(RunContext)
