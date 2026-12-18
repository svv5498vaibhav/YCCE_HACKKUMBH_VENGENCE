import { useEffect, useRef, useState, type FormEvent } from 'react'
import { isAxiosError } from 'axios'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowLeftRight, Play, RotateCcw, Upload } from 'lucide-react'
import { Help } from '@/components/Help'
import { Button } from '@/components/ui/button'
import { Assumptions, PackageInfo, Receipts } from '@/components/RunDetails'
import { useWorkspace } from '@/hooks/useCases'
import { api } from '@/services/api'
import type { ResearchCase } from '@/types/cases'
import { preset, type Catalog, type Pair } from '@/types/runs'

type Choice = { id: number; file?: File; source: string }
const blank = (): Choice[] => [0, 1].map(id => ({ id, source: 'User upload' }))
const scenarioFields = [
  ['generations', 'Generations', 50, 100],
  ['trials', 'Trials', 1, 10000],
  ['seed', 'Seed', 0, 2147483647],
] as const

export function Genome() {
  const { current, dirty } = useWorkspace()
  if (!current || dirty) return <div className="space-y-4">
    <h2 className="text-xl font-semibold">Genome inputs</h2>
    <p>Save your case details before registering inputs.</p>
    <Button asChild><Link to={current ? '/projects' : '/projects/new'}>Return to setup</Link></Button>
  </div>
  return <Inputs item={current} />
}

function Inputs({ item }: { item: ResearchCase }) {
  const { guest, selectRun, history, setReadyCase } = useWorkspace()
  const navigate = useNavigate()
  const [pair, setPair] = useState<Pair>()
  const [choices, setChoices] = useState(blank)
  const [catalog, setCatalog] = useState<Catalog>()
  const [selected, setSelected] = useState<string[]>([])
  const [params, setParams] = useState(preset)
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const [reload, setReload] = useState(0)
  const controller = useRef<AbortController | null>(null)
  const lock = useRef(false)
  const url = '/cases/' + item.caseId
  const headers = { 'X-CSRF-Token': guest?.csrfToken }
  const staged = choices.some(choice => choice.file)
  const tooBig = choices.some(choice => pair && choice.file && choice.file.size > pair.maxUploadBytes)

  useEffect(() => {
    const ctl = new AbortController()
    controller.current = ctl
    const { signal } = ctl
    setError('')
    setCatalog(undefined)
    setSelected([])
    Promise.all([
      api.get<Pair>(url + '/files', { signal }),
      api.get<Catalog>('/datasets', { params: { caseId: item.caseId }, signal, timeout: 60000 }),
    ]).then(([files, packages]) => {
      if (!signal.aborted) {
        setPair(files.data)
        setCatalog(packages.data)
        setReadyCase(files.data.pairId ? item.caseId : '')
      }
    }).catch(() => { if (!signal.aborted) setError('Could not load case inputs. Refresh to retry.') })
    return () => ctl.abort()
  }, [item.caseId, url, reload, setReadyCase])

  async function submit(event: FormEvent, action: 'upload' | 'run') {
    event.preventDefault()
    const signal = controller.current?.signal
    if (lock.current || !pair || !signal || signal.aborted) return
    setError('')
    setBusy(action)
    lock.current = true
    try {
      if (action === 'upload') {
        const body = new FormData()
        choices.forEach(({file, source}, i) => {
          const role = i ? 'B' : 'A'
          if (file) body.append(role, file)
          body.append('source' + role, source)
        })
        const response = await api.post<Pair>(url + '/files', body, { headers, signal, timeout: 60000 })
        if (signal.aborted) return
        setPair(response.data)
        setReadyCase(item.caseId)
        setChoices(blank())
      } else {
        const payload = { pairId: pair.pairId, datasetIds: selected, parameters: params }
        const key = 'gro.pending.' + item.caseId
        const signature = JSON.stringify([item.updatedAt, payload, catalog?.items.filter(d => selected.includes(d.datasetId))])
        const prior = JSON.parse(sessionStorage.getItem(key) ?? 'null')
        const token = prior?.signature === signature ? prior.token : crypto.randomUUID()
        sessionStorage.setItem(key, JSON.stringify({ signature, token }))
        const response = await api.post<{ runId: string }>(url + '/runs', payload, {
          headers: { ...headers, 'Idempotency-Key': token }, signal, timeout: 60000,
        })
        if (signal.aborted) return
        sessionStorage.removeItem(key)
        selectRun(response.data.runId)
        navigate('/results')
      }
    } catch (err) {
      if (!signal.aborted) setError((isAxiosError(err) && err.response?.data?.error?.message) ||
        'The request failed. Check your connection and retry.')
    } finally {
      lock.current = false
      if (!signal.aborted) setBusy('')
    }
  }

  return <div className="min-w-0 space-y-6">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <h2 className="text-xl font-bold">Genome inputs</h2>
      {!!history.length && <Link to="/results" className="font-semibold text-primary">View run history →</Link>}
    </div>
    <section className="space-y-4 rounded-xl border p-5">
      <h3 className="font-semibold">1. Assign private files</h3>
      <p className="text-sm text-muted-foreground">One FASTA record per role (.fa, .fas, .fna or .fasta).
        {pair && ' Limit ' + pair.maxUploadBytes.toLocaleString() + ' bytes per file.'}</p>
      <Help>FASTA is a text format with a header and sequence. A SHA-256 checksum identifies the exact file bytes. Acceptance does not establish scientific validity.</Help>
      <form key={pair?.pairId ?? 'empty'} className="space-y-4" onSubmit={event => submit(event, 'upload')}>
        <fieldset disabled={!!busy} className="grid min-w-0 gap-4 xl:grid-cols-2">
          {choices.map((choice, index) => {
            const role = index ? 'B' : 'A'
            const update = (change: Partial<Choice>) => setChoices(choices.map(c => c.id === choice.id ? { ...c, ...change } : c))
            return <div key={choice.id} className="min-w-0 space-y-3 rounded-lg bg-slate-50 p-4 text-sm">
              <label className="block font-semibold break-words">Role {role} · {(index ? item.livingRelativeB : item.speciesA) || 'Species not entered'}
                <input type="file" required accept=".fa,.fas,.fna,.fasta" aria-label={'FASTA ' + role}
                  className="mt-3 block w-full truncate font-normal file:mr-3 file:cursor-pointer file:rounded-md file:border file:bg-white file:px-3 file:py-2"
                  onChange={event => update({ file: event.target.files?.[0] })} />
              </label>
              <label className="block">Source for {role}
                <input className="mt-1 w-full rounded-md border bg-white p-2" required maxLength={160}
                  value={choice.source} onChange={event => update({ source: event.target.value })} />
              </label>
            </div>
          })}
        </fieldset>
        {staged && <p className="text-sm break-all" aria-live="polite">A — {choices[0].file?.name || 'Choose file'} · B — {choices[1].file?.name || 'Choose file'}</p>}
        {tooBig && <p role="alert" className="text-rose-800">File exceeds the per-file size limit.</p>}
        <div className="flex flex-wrap items-center gap-2">
          <Button type="button" variant="ghost" disabled={!!busy || !staged} onClick={() => setChoices([...choices].reverse())}>
            <ArrowLeftRight size={16} />Swap roles
          </Button>
          <Button disabled={!!busy || !pair || !!tooBig || choices.some(c => !c.file)}>
            <Upload size={16} />{busy === 'upload' ? 'Registering…' : 'Register files'}
          </Button>
          {staged && <Button type="reset" variant="ghost" disabled={!!busy} onClick={() => setChoices(blank())}>Cancel selection</Button>}
        </div>
        {error && staged && <p role="alert" className="text-sm text-rose-900">{error}</p>}
      </form>
      {!!pair?.files.length && <>
        <h3 className="font-semibold">Input receipt</h3>
        <Receipts files={pair.files} />
        <p role="status" className="text-sm text-amber-900">{pair.notice}</p>
      </>}
    </section>
    <section className="space-y-4 rounded-xl border p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-semibold">2. Regional packages</h3>
        <Button variant="ghost" disabled={!!busy} onClick={() => setReload(n => n + 1)}><RotateCcw size={15} />Refresh</Button>
      </div>
      {!catalog && !error && <p>Checking local files…</p>}
      {catalog?.warnings.map(w => <p key={w} className="text-sm text-amber-900">{w}</p>)}
      {catalog?.items.map(d => <label key={d.datasetId} className="flex items-start gap-3 rounded-lg border p-4">
        <input className="mt-1 size-4 shrink-0 accent-primary" type="checkbox" checked={selected.includes(d.datasetId)}
          disabled={d.status !== 'available' || !!busy} onChange={e => setSelected(e.target.checked
            ? [...selected, d.datasetId] : selected.filter(key => key !== d.datasetId))} />
          <div className="min-w-0"><span className="text-sm font-semibold capitalize">{d.status}</span>
          <PackageInfo item={d} /></div>
      </label>)}
      {!selected.length && <p className="text-sm text-muted-foreground">No package selected. Habitat will be blocked. No substitute species will be used.</p>}
    </section>
    <form onSubmit={event => submit(event, 'run')} className="space-y-4 rounded-xl border p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-semibold">3. Run settings</h3>
        <Button type="button" variant="ghost" disabled={!!busy} onClick={() => setParams(preset)}><RotateCcw size={15} />Apply judge preset</Button>
      </div>
      <fieldset className="grid min-w-0 gap-4 sm:grid-cols-3" disabled={!!busy}>
        {scenarioFields.map(([key, title, min, max]) => <label key={key} className="text-sm font-semibold">{title}
          <input type="number" required min={min} max={max} step="1" className="mt-2 w-full rounded-lg border p-3 font-normal"
            value={Number.isNaN(params[key]) ? '' : params[key]} onChange={e => setParams({ ...params, [key]: e.target.valueAsNumber })} />
          <span className="text-xs font-normal text-muted-foreground">{min}–{max.toLocaleString()}</span>
        </label>)}
      </fieldset>
      <Help>Founders are the starting individuals. Trials repeat a scenario. A seed fixes the starting random sequence. Warming is the change from baseline.</Help>
      {scenarioFields.every(([key,,min,max]) => Number.isInteger(params[key]) && params[key] >= min && params[key] <= max)
        ? <Assumptions parameters={params} /> : <p>Enter whole numbers in the ranges above.</p>}
      <p className="text-sm text-muted-foreground">Each submission freezes the saved inputs. Engines that are unavailable will report blocked without measurements.</p>
      {(!pair?.pairId || staged) && <p className="text-sm font-medium">Register both files before starting a run.</p>}
      <div className={pair?.pairId && !staged ? 'mobile-action' : ''}>
        <Button disabled={!pair?.pairId || staged || !catalog || !!busy}><Play size={16} />{busy === 'run' ? 'Queuing…' : 'Run analysis'}</Button>
      </div>
    </form>
    {error && !staged && <p role="alert" className="rounded-lg bg-rose-50 p-4 text-rose-900">{error}</p>}
  </div>
}
