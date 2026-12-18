import { useCallback, useEffect, useState } from 'react'
import { isAxiosError } from 'axios'
import { useNavigate, useOutletContext } from 'react-router-dom'
import { api } from '@/services/api'
import { useRuns } from '@/hooks/useRuns'
import { blank, fields, type CaseFields, type Guest, type ResearchCase } from '@/types/cases'

const selection = 'gro.selectedCase'
const unauthorized = (e: unknown) => isAxiosError(e) && e.response?.status === 401

export function useCases() {
  const navigate = useNavigate()
  const [guest, setGuest] = useState<Guest | null>(null)
  const [items, setItems] = useState<ResearchCase[]>([])
  const [readyCase, setReadyCase] = useState('')
  const [current, setCurrent] = useState<ResearchCase>()
  const [form, setForm] = useState<CaseFields>(blank)
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [attempt, setAttempt] = useState(0)
  const dirty = fields.some(field => form[field] !== (current ?? blank)[field])
  const missing = fields.filter(field => !form[field].trim())
  const headers = { 'X-CSRF-Token': guest?.csrfToken }

  const select = useCallback((item?: ResearchCase) => {
    setCurrent(item)
    const values = { ...blank }
    for (const key of fields) values[key] = item?.[key] ?? ''
    setForm(values)
    if (item) sessionStorage.setItem(selection, item.caseId)
    else sessionStorage.removeItem(selection)
    setNotice('')
    setError('')
  }, [])

  const reset = useCallback((message: string) => {
    select()
    setGuest(null)
    setItems([])
    setNotice(message)
    navigate('/', { replace: true })
  }, [navigate, select])

  useEffect(() => {
    const ctl = new AbortController()
    const { signal } = ctl
    async function restore() {
      setBusy(true)
      setError('')
      try {
        const session = await api.get<Guest>('/auth/session', { signal })
        const list = await api.get<ResearchCase[]>('/cases', { signal })
        if (signal.aborted) return
        setGuest(session.data)
        setItems(list.data)
        const id = sessionStorage.getItem(selection)
        select(list.data.find(item => item.caseId === id))
      } catch (e) {
        if (signal.aborted) return
        if (unauthorized(e)) {
          if (sessionStorage.getItem(selection)) setNotice('Your guest session ended. Start a new demo to continue.')
          sessionStorage.removeItem(selection)
        } else setError('Could not load the workspace. Check the connection and retry.')
      } finally {
        if (!signal.aborted) setBusy(false)
      }
    }
    void restore()
    return () => ctl.abort()
  }, [attempt, select])

  useEffect(() => {
    if (!guest) return
    const expire = () => reset('Your guest session expired. Start a new demo to continue.')
    const timer = window.setTimeout(expire, Math.max(0, Date.parse(guest.expiresAt) - Date.now()))
    const verify = async () => {
      try {
        const { data } = await api.get<Guest>('/auth/session')
        if (data.csrfToken !== guest.csrfToken) expire()
      } catch (e) { if (unauthorized(e)) expire() }
    }
    window.addEventListener('focus', verify)
    return () => { clearTimeout(timer); window.removeEventListener('focus', verify) }
  }, [guest, reset])

  useEffect(() => {
    if (!dirty) return
    function warn(event: BeforeUnloadEvent) { event.preventDefault(); event.returnValue = true }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [dirty])

  async function action(work: () => Promise<void>) {
    if (busy) return
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await work()
    } catch (e) {
      if (unauthorized(e)) reset('Your session ended. Start a new demo to continue.')
      else setError((isAxiosError(e) && e.response?.data?.error?.message) ||
        'Request failed. Check the connection and try again.')
    } finally { setBusy(false) }
  }

  function start() {
    return action(async () => {
      const { data } = await api.post<Guest>('/auth/demo', {}, { headers: { 'X-Requested-With': 'JudgeDemo' } })
      setGuest(data)
      select()
      navigate('/projects/new')
    })
  }

  function open(id?: string) {
    if (id && id === current?.caseId) return navigate('/projects')
    if (dirty && !window.confirm('Discard unsaved changes to this case?')) return
    return action(async () => {
      select(id ? (await api.get<ResearchCase>('/cases/' + id)).data : undefined)
      navigate(id ? '/projects' : '/projects/new')
    })
  }

  function save() {
    return action(async () => {
      const payload: Partial<CaseFields> = {}
      for (const field of fields) {
        if (!current || form[field] !== current[field]) payload[field] = form[field].trim()
      }
      const { data } = current
        ? await api.patch<ResearchCase>('/cases/' + current.caseId, payload, { headers })
        : await api.post<ResearchCase>('/cases', payload, { headers })
      setItems(previous => [data, ...previous.filter(item => item.caseId !== data.caseId)])
      select(data)
      setNotice('Case saved')
      navigate('/projects', { replace: true })
    })
  }

  function logout() {
    if (!window.confirm('Log out and end this demo? You will lose access to these guest cases.')) return
    return action(async () => {
      await api.post('/auth/logout', {}, { headers })
      reset('You have logged out.')
    })
  }

  const runs = useRuns(current?.caseId)
  return { guest, items, current, form, setForm, busy, error, notice, dirty, missing, ...runs,
    readyCase, setReadyCase, start, open, save, logout, retry: () => setAttempt(n => n + 1) }
}

export const useWorkspace = () => useOutletContext<ReturnType<typeof useCases>>()
