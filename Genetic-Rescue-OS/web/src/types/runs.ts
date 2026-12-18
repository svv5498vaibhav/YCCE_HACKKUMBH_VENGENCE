import type { ResearchCase } from './cases'

export interface Receipt {
  artifactId: string
  pairId: string
  role: 'A' | 'B'
  filename: string
  source: string
  sha256: string
  sizeBytes: number
  createdAt: string
}

export interface Pair {
  pairId: string | null
  files: Receipt[]
  notice: string
  maxUploadBytes: number
}

export interface Dataset {
  datasetId: string
  status: 'available' | 'missing' | 'incompatible'
  reason?: string
  source: string
  version: string
  citation: string
  date: string
  licence: string
  units: string
  region: string
  focalSpecies: string
  sha256: string
  sizeBytes: number
  synthetic: boolean
}

export type Catalog = { items: Dataset[]; warnings: string[] }
export type Parameters = { founders: number; generations: number; seed: number; trials: number; warmingC: number[] }
export const preset: Parameters = { founders: 12, generations: 50, trials: 50, seed: 628, warmingC: [0, 2.5] }

export type State = 'queued' | 'running' | 'complete' | 'blocked' | 'failed'
export type Run = {
  runId: string
  fingerprint: string
  caseId: string
  createdAt: string
  state: State
  warnings: string[]
  verdict: string
  modules: Record<string, State>
  snapshot: { files: Receipt[]; case: ResearchCase; datasets: Dataset[]; parameters: Parameters }
}

export type RunSummary = Omit<Run, 'snapshot'>
export type Results = {
  runId: string
  total: number
  items: Array<{
    runId: string; module: string; state: State; elapsedMs: number | null
    metrics: Record<string, unknown>; warnings: string[]; errors: string[]
  }>
}
