import { Database, RefreshCw, Server } from 'lucide-react'
import { useSystem } from '@/hooks/useSystem'
import { Button } from './ui/button'
import { cn } from '@/utils/cn'

export function SystemStatus() {
  const { system, retry } = useSystem()
  const loading = system === undefined
  const rows = [
    { label: 'FastAPI', icon: Server, good: !!system,
      value: system ? 'Online' : 'Unavailable' },
    { label: 'MongoDB', icon: Database, good: system?.health.mongodb === 'connected',
      value: system ? { connected: 'Connected', disconnected: 'Disconnected',
        setup_failed: 'Setup failed' }[system.health.mongodb] : 'Unknown' },
  ]
  return <section className="rounded-2xl border bg-white px-6 py-4" aria-live="polite">
    <div className="mb-3 flex items-center justify-between">
      <h2 className="text-lg font-semibold tracking-tight">System status</h2>
      <Button variant="ghost" disabled={loading} onClick={retry} aria-label="Refresh status">
        <RefreshCw size={16} className={cn(loading && 'animate-spin')} />
      </Button>
    </div>
    {rows.map(({ label, icon: Icon, good, value }) =>
      <div key={label} className="flex items-center gap-2.5 border-t py-4 text-sm">
        <Icon size={17} className="text-muted-foreground" />{label}
        <span className={cn('ml-auto flex items-center gap-2 font-medium',
          loading ? 'text-muted-foreground' : good ? 'text-primary' : 'text-amber-800')}>
          <span className="size-2 rounded-full bg-current" />{loading ? 'Checking…' : value}
        </span>
      </div>)}
    <div className="flex justify-between border-t pt-4 pb-1 text-sm text-muted-foreground">
      API version <span className="font-mono">{system ? 'v' + system.version.version : '—'}</span>
    </div>
  </section>
}
