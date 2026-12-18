import axios from 'axios'
import type { Health, Version } from '@/types/system'

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  withCredentials: true,
  timeout: 8000,
})

export async function getSystem(signal: AbortSignal) {
  const [health, version] = await Promise.all([
    api.get<Health>('/health', { signal, validateStatus: s => s === 200 || s === 503 }),
    api.get<Version>('/version', { signal }),
  ])
  if (!health.data.mongodb || !version.data.version) throw new Error('Invalid API response')
  return { health: health.data, version: version.data }
}
