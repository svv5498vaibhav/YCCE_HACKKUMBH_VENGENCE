import { useEffect, useRef, useState } from 'react'
import { isAxiosError } from 'axios'
import { ChevronLeft, ChevronRight, RotateCcw } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Help } from '@/components/Help'
import { Receipts, PackageInfo, Assumptions } from '@/components/RunDetails'
import { useWorkspace } from '@/hooks/useCases'
import { api } from '@/services/api'
import type { Run, Results as ResultPage } from '@/types/runs'

const measurementNames: Record<string, string> = {
  suitableAreaKm2: 'Suitable area (km²)', identity: 'Sequence identity',
  lossProbability: 'Loss probability', auditFindings: 'Audit findings',
}

export function Results() {
  const { current, run, history, selectRun } = useWorkspace()
  return <section className="min-w-0 space-y-5">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <h2 className="text-xl font-bold">Run history</h2>
      <Button asChild><Link to={current ? '/genome' : '/projects/new'}>
        <RotateCcw size={16} />{current ? 'Configure another run' : 'Set up a case'}
      </Link></Button>
    </div>
    {history.length ? <label className="block text-sm font-semibold">Select run
      <select value={run?.runId ?? ''} onChange={event => selectRun(event.target.value)}
        className="mt-2 w-full rounded-lg border bg-white p-3 font-normal">
        {!run && <option value="" disabled>Loading snapshot…</option>}
        {history.map(row => <option key={row.runId} value={row.runId}>
          {new Date(row.createdAt).toLocaleString()} · {row.state} · {row.runId}
        </option>)}
      </select>
    </label> : <p>No runs registered for this case.</p>}
    {run && <RunPanel key={run.runId} run={run} />}
  </section>
}

function RunPanel({ run }: { run: Run }) {
  const { guest, dirty, selectRun } = useWorkspace()
  const [repeating, setRepeating] = useState(false)
  const [repeatError, setRepeatError] = useState('')
  const repeat = useRef<AbortController | null>(null)
  const requestId = useRef(crypto.randomUUID())
  const [page, setPage] = useState(1)
  const [module, setModule] = useState('')
  const [result, setResult] = useState<ResultPage>()
  const [failed, setFailed] = useState(false)
  const [retry, setRetry] = useState(0)
  const pageSize = 2
  const active = ['queued', 'running'].includes(run.state)
  const completed = Object.keys(run.modules).length
  const { snapshot } = run

  useEffect(() => () => repeat.current?.abort(), [])

  async function rerun() {
    if (repeat.current || dirty) return
    const controller = new AbortController()
    repeat.current = controller
    setRepeating(true)
    setRepeatError('')
    try {
      const { data } = await api.post<{ runId: string }>('/cases/' + run.caseId + '/runs', {
        pairId: snapshot.files[0].pairId,
        parameters: snapshot.parameters,
        datasetIds: snapshot.datasets.map(d => d.datasetId),
        expectedFingerprint: run.fingerprint,
      }, {
        signal: controller.signal, timeout: 60000,
        headers: { 'X-CSRF-Token': guest?.csrfToken, 'Idempotency-Key': requestId.current },
      })
      if (!controller.signal.aborted) selectRun(data.runId)
    } catch (error) {
      if (!controller.signal.aborted) {
        setRepeatError((isAxiosError(error) && error.response?.data?.error?.message) || 'Could not queue the rerun. Retry.')
        repeat.current = null
        setRepeating(false)
      }
    }
  }

  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    setFailed(false)
    setResult(undefined)
    api.get<ResultPage>('/runs/' + run.runId + '/results', {
      signal, params: { page, pageSize, module: module || undefined },
    }).then(({ data }) => {
      if (!signal.aborted && data.runId === run.runId) setResult(data)
    }).catch(() => { if (!signal.aborted) setFailed(true) })
    return () => controller.abort()
  }, [run.runId, completed, run.state, module, page, retry])

  return <>
    <div className="space-y-3 rounded-xl border p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-semibold capitalize">Execution · {run.state}</h3>
        <p className="text-sm">Scientific verdict · {run.verdict}</p>
      </div>
      <p role="status" className="text-sm text-muted-foreground">{completed} of 4 module responses
        {active && ' · Checking every 2 seconds'}</p>
      <Help>Execution shows whether software finished. A blocked module lacks a prerequisite or implementation. A scientific verdict requires separate evidence.</Help>
      {!!run.warnings.length && <ul className="list-disc space-y-1 rounded-lg bg-amber-50 px-7 py-3 text-sm text-amber-950">
        {run.warnings.map(w => <li key={w}>{w}</li>)}
      </ul>}
    </div>
    <section className="space-y-4 rounded-xl border p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-semibold">Module responses</h3>
        <select aria-label="Filter module" className="rounded-lg border bg-white px-3 py-2 text-sm"
          value={module} onChange={e => { setModule(e.target.value); setPage(1) }}>
          <option value="">All modules</option>
          {['genomics','safety','population','habitat'].map(name => <option key={name} value={name}>{name}</option>)}
        </select>
      </div>
      {failed ? <Button variant="ghost" onClick={() => setRetry(n => n + 1)}>Retry results</Button>
        : !result ? <p>Loading responses…</p> : !result.total ? <p className="text-sm text-muted-foreground">No saved responses for this selection yet.</p>
        : <>
          {result.items.map(row => <article key={row.module} className="space-y-2 border-t pt-4 text-sm">
            <div className="flex flex-wrap justify-between gap-2 font-semibold capitalize">
              <h4>{row.module} · {row.state}</h4>
              <span className="font-normal normal-case text-muted-foreground">{row.elapsedMs === null ? 'Time unavailable' : row.elapsedMs.toLocaleString() + ' ms'}</span>
            </div>
            {[...row.errors, ...row.warnings].map((message,i) => <p key={i}>{message}</p>)}
            {!Object.keys(row.metrics).length ? <p className="text-muted-foreground">No measurements returned.</p> :
              <dl>{Object.entries(row.metrics).map(([key, value]) =>
                <div key={key} className="flex flex-wrap gap-x-3 text-muted-foreground">
                  <dt>{measurementNames[key] ?? key}</dt>
                  <dd className="font-medium break-all">{value === null ? 'Unavailable' : JSON.stringify(value)}</dd>
                </div>)}</dl>}
          </article>)}
          <div className="flex items-center justify-end gap-3 text-sm">
            <Button aria-label="Previous page" variant="ghost" disabled={page === 1} onClick={() => setPage(page-1)}><ChevronLeft size={18} /></Button>
            Page {page} of {Math.ceil(result.total / pageSize)}
            <Button aria-label="Next page" variant="ghost" disabled={page * pageSize >= result.total} onClick={() => setPage(page+1)}><ChevronRight size={18} /></Button>
          </div>
        </>}
    </section>
    <section className="space-y-4 rounded-xl border p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-semibold">Frozen inputs</h3>
        {!active && <Button onClick={rerun} disabled={repeating || dirty}>
          <RotateCcw size={16} />{repeating ? 'Queuing…' : 'Rerun these inputs'}
        </Button>}
      </div>
      {repeatError && <p role="alert" className="text-rose-900">{repeatError}</p>}
      <p className="break-words text-sm">{snapshot.case.name || 'Untitled case'} · A — {snapshot.case.speciesA || 'Unspecified'} · B — {snapshot.case.livingRelativeB || 'Unspecified'}</p>
      <p className="break-words text-sm">Focal species — {snapshot.case.focalSpecies || 'Unspecified'} · Study area — {snapshot.case.studyArea || 'Unspecified'}</p>
      <Assumptions parameters={snapshot.parameters} />
      <Receipts files={snapshot.files} />
      {snapshot.datasets.map(item => <PackageInfo key={item.datasetId} item={item} />)}
      {!snapshot.datasets.length && <p className="text-sm text-muted-foreground">No regional packages in this snapshot.</p>}
    </section>
  </>
}
