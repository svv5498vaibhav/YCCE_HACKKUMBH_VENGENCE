import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { ErrorBoundary } from '@/components/ErrorBoundary'
import { Workspace } from '@/layouts/Workspace'
import { Dashboard } from '@/pages/Dashboard'
import { Placeholder } from '@/pages/Placeholder'
import { Setup } from '@/pages/Setup'
import { Genome } from '@/pages/Genome'
import { Results } from '@/pages/Results'
import { modules } from '@/navigation'
import './index.css'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <ErrorBoundary>
      <BrowserRouter>
        <Routes>
          <Route element={<Workspace />}>
            {['/', '/dashboard', '/login', '/judge'].map(path =>
              <Route key={path} path={path} element={<Dashboard />} />)}
            {['/projects', '/projects/new'].map(path =>
              <Route key={path} path={path} element={<Setup />} />)}
            <Route path="/genome" element={<Genome />} />
            <Route path="/results" element={<Results />} />
            {modules.filter(mod => mod.path !== '/genome').map(mod =>
              <Route key={mod.path} path={mod.path} element={<Placeholder key={mod.path} module={mod} />} />)}
            <Route path="*" element={<Placeholder />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </ErrorBoundary>
  </StrictMode>,
)
