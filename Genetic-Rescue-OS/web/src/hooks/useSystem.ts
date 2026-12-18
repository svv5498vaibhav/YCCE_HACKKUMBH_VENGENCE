import { useEffect, useState } from 'react'
import { getSystem } from '@/services/api'

export function useSystem() {
  const [attempt, setAttempt] = useState(0)
  const [system, setSystem] = useState<Awaited<ReturnType<typeof getSystem>> | null>()
  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    getSystem(signal)
      .then(data => { if (!signal.aborted) setSystem(data) })
      .catch(() => { if (!signal.aborted) setSystem(null) })
    return () => controller.abort()
  }, [attempt])
  return { system, retry: () => { setSystem(undefined); setAttempt(n => n + 1) } }
}
