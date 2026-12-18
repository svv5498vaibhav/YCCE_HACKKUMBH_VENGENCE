import { useEffect, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { api } from '@/services/api'
import type { Run, RunSummary } from '@/types/runs'

export function useRuns(caseId?: string) {
  const { pathname } = useLocation()
  const [history, setHistory] = useState<RunSummary[]>([])
  const [detail, setDetail] = useState<Run>()
  const [choice, setChoice] = useState({ caseId: '', id: '' })
  const [error, setError] = useState('')
  const [attempt, retry] = useState(0)
  const selected = choice.caseId === caseId ? choice.id : ''
  const run = detail?.caseId === caseId && (!selected || selected === detail?.runId) ? detail : undefined

  useEffect(() => {
    if (!caseId) {
      setDetail(undefined)
      setHistory([])
      setError('')
      return
    }
    const controller = new AbortController()
    const { signal } = controller
    let timer: number | undefined
    setError('')

    async function poll(id: string) {
      try {
        const { data } = await api.get<Run>('/runs/' + id, { signal })
        if (signal.aborted || data.runId !== id || data.caseId !== caseId) return
        setError('')
        setDetail(data)
        setHistory(rows => rows.map(row => row.runId === id ? data : row))
        if (pathname === '/results' && (data.state === 'queued' || data.state === 'running')) {
          timer = window.setTimeout(() => void poll(id), 2000)
        }
      } catch {
        if (!signal.aborted) {
          setError('Run status unavailable.')
          if (pathname === '/results') timer = window.setTimeout(() => void poll(id), 2000)
        }
      }
    }

    api.get<RunSummary[]>('/cases/' + caseId + '/runs', { signal }).then(({ data }) => {
      if (signal.aborted) return
      setHistory(data)
      const id = data.find(row => row.runId === selected)?.runId ?? data[0]?.runId
      if (id) void poll(id)
      else setDetail(undefined)
    }).catch(() => { if (!signal.aborted) setError('Could not load run history.') })
    return () => { controller.abort(); clearTimeout(timer) }
  }, [caseId, selected, pathname, attempt])

  function selectRun(id: string) {
    if (caseId) setChoice({ caseId, id })
  }
  return { run, history: history.filter(row => row.caseId === caseId), selectRun,
    runError: error, retryRuns: () => retry(n => n + 1) }
}
