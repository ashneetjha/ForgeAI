import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { ThemeProvider } from './themes/ThemeContext'
import { RunProvider } from './hooks/RunContext'
import { AppShell } from './layouts/AppShell'
import { OverviewPage } from './pages/OverviewPage'
import { WizardPage } from './pages/WizardPage'
import { DocumentsPage } from './pages/DocumentsPage'
import { MonitorPage } from './pages/MonitorPage'
import { CheckpointPage } from './pages/CheckpointPage'
import { AgentDetailPage } from './pages/AgentDetailPage'
import { TournamentPage } from './pages/TournamentPage'
import { EvaluationPage } from './pages/EvaluationPage'
import { OptimizationPage } from './pages/OptimizationPage'
import { BaselinePage } from './pages/BaselinePage'
import { RegressionPage } from './pages/RegressionPage'
import { PlaygroundPage } from './pages/PlaygroundPage'
import { TracePage } from './pages/TracePage'
import { ReportsPage } from './pages/ReportsPage'
import { SettingsPage } from './pages/SettingsPage'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 5000,
    },
  },
})

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <BrowserRouter>
          <RunProvider>
            <AppShell>
              <Routes>
                <Route path="/" element={<OverviewPage />} />
                <Route path="/wizard" element={<WizardPage />} />
                <Route path="/documents" element={<DocumentsPage />} />
                <Route path="/monitor" element={<MonitorPage />} />
                <Route path="/checkpoint" element={<CheckpointPage />} />
                <Route path="/agent" element={<AgentDetailPage />} />
                <Route path="/tournament" element={<TournamentPage />} />
                <Route path="/evaluation" element={<EvaluationPage />} />
                <Route path="/optimization" element={<OptimizationPage />} />
                <Route path="/baseline" element={<BaselinePage />} />
                <Route path="/regression" element={<RegressionPage />} />
                <Route path="/playground" element={<PlaygroundPage />} />
                <Route path="/trace" element={<TracePage />} />
                <Route path="/reports" element={<ReportsPage />} />
                <Route path="/settings" element={<SettingsPage />} />
              </Routes>
            </AppShell>
          </RunProvider>
        </BrowserRouter>
      </ThemeProvider>
    </QueryClientProvider>
  )
}

export default App
