import { useState } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import { ClipboardList, Dna, FolderPlus, LayoutDashboard, LogOut, Menu, X, Clock3, AlertCircle } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { useCases } from '@/hooks/useCases'
import { caseTitle } from '@/types/cases'
import { modules, results } from '@/navigation'
import { cn } from '@/utils/cn'
import { Dashboard } from '@/pages/Dashboard'

export function Workspace() {
  const [open, setOpen] = useState(false)
  const state = useCases()
  const { guest, items, busy, current, notice, error, dirty, missing } = state
  const { pathname } = useLocation()
  const { run, runError, retryRuns } = state
  const origin = run?.snapshot.datasets.some(d => d.synthetic) ? 'Includes synthetic data' : 'Private upload'
  const received = state.readyCase === current?.caseId
  const next = dirty ? 'Save case' : !current ? 'Save setup' : received && pathname === '/genome'
    ? 'Review run settings' : !run ? 'Register files in Genome'
    : ['running', 'queued'].includes(run.state) ? 'Track progress in Results' : 'Review results'
  const setup = pathname.startsWith('/projects')
  const status = dirty ? 'Unsaved changes' : !current ? 'New case' : missing.length ? 'Draft' : 'Setup saved'
  const heading = current ? caseTitle(current) : 'New case'
  const links = [
    { path: '/dashboard', title: 'Dashboard', icon: LayoutDashboard },
    { path: current ? '/projects' : '/projects/new', title: 'Setup', icon: ClipboardList },
    ...modules,
    results,
  ]
  return <div className="min-h-screen">
    <header className="flex min-h-17 items-center justify-between gap-2 border-b px-4 sm:px-7">
      <Link to="/" className="flex items-center gap-2.5 text-base font-bold tracking-tight sm:text-lg">
        <span className="rounded-xl bg-primary p-1.5 text-white"><Dna size={24} /></span>
        Genetic Rescue OS
      </Link>
      {guest ? <div className="flex items-center gap-2 sm:gap-5">
        <span className="hidden items-center gap-2 text-sm text-muted-foreground md:flex">
          <Clock3 size={16} />Judge Demo · Ends {new Date(guest.expiresAt).toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'})}
        </span>
        <Button variant="ghost" disabled={busy} onClick={state.logout}><LogOut size={16} />Log out</Button>
        <Button variant="ghost" className="lg:hidden" aria-label="Toggle navigation"
          aria-expanded={open} onClick={() => setOpen(!open)}>{open ? <X /> : <Menu />}</Button>
      </div> : <span className="text-xs font-semibold tracking-wide text-muted-foreground">HackKumbh 2026</span>}
    </header>
    <div className={cn(guest && 'lg:grid lg:min-h-[calc(100vh-4.25rem)] lg:grid-cols-[244px_minmax(0,1fr)]')}>
      {guest && <aside className={cn('border-b p-5 lg:block lg:border-r lg:border-b-0', !open && 'hidden')}>
        <label htmlFor="switcher" className="text-xs font-bold tracking-widest text-muted-foreground uppercase">Research case</label>
        <select id="switcher" aria-label="Switch case" value={current?.caseId ?? ''} disabled={busy || !items.length}
          className="mt-2 w-full rounded-lg border bg-white px-2 py-2.5 text-sm font-medium"
          onChange={e => { setOpen(false); void state.open(e.target.value) }}>
          {!current && <option value="" disabled>New case</option>}
          {items.map(item => <option key={item.caseId} value={item.caseId}>{caseTitle(item)}</option>)}
        </select>
        <Button variant="ghost" className="mt-2 w-full justify-start text-primary" disabled={busy}
          onClick={() => { setOpen(false); void state.open() }}><FolderPlus size={17} />New case</Button>
        <nav className="mt-4 space-y-1 border-t pt-5" aria-label="Workspace">
          {links.map(({ path, title, icon: Icon }) => <NavLink key={path} to={path} onClick={() => setOpen(false)}
            className={({isActive}) => cn('flex items-center gap-3 rounded-lg px-3 py-3 text-sm font-medium hover:bg-muted',
              (isActive || (title === 'Setup' && setup) || (title === 'Dashboard' && pathname === '/'))
                ? 'bg-muted text-primary' : 'text-muted-foreground')}>
            <Icon size={18} />{title}</NavLink>)}
        </nav>
      </aside>}
      <main className={cn('mx-auto w-full min-w-0 max-w-[1220px] space-y-6 px-5 py-7 max-sm:pb-28 sm:px-9 lg:py-10',
        open && guest && 'max-lg:hidden')}>
        {guest && <p className="flex items-center gap-2 text-xs font-medium text-muted-foreground md:hidden">
          <Clock3 size={14} />Judge Demo · Ends {new Date(guest.expiresAt).toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'})}
        </p>}
        {guest && <section className="space-y-3 border-b pb-5">
          <h1 className="truncate text-2xl font-bold tracking-tight sm:text-3xl" title={heading}>{heading}</h1>
          <dl className="flex flex-wrap gap-x-6 gap-y-2 text-sm">
            {[['Run ID', run?.runId || 'No run'], ['Origin', run ? origin : received ? 'Private upload' : current || dirty ? 'Manual entry' : 'No data'],
              ['Status', run?.state ?? status], ['Next', next]].map(([label, value]) =>
              <div key={label} className="flex min-w-0 gap-2"><dt className="shrink-0 text-muted-foreground">{label}</dt>
                <dd className="font-semibold [overflow-wrap:anywhere]">{value}</dd></div>)}
          </dl>
        </section>}
        {runError && <div role="alert">{runError} <Button variant="ghost" onClick={retryRuns}>Retry</Button></div>}
        {error && <div role="alert" className="flex flex-wrap items-center gap-2 rounded-lg bg-rose-50 p-3 text-sm text-rose-900">
          <AlertCircle size={17} />{error}{!guest && <Button variant="ghost" onClick={state.retry}>Retry</Button>}
        </div>}
        {notice && !dirty && (!guest || setup) && <p role="status" className="text-sm font-semibold text-primary">{notice}</p>}
        {guest ? <Outlet key={current?.caseId ?? 'draft'} context={state} /> : <Dashboard landing={state} />}
      </main>
    </div>
  </div>
}
