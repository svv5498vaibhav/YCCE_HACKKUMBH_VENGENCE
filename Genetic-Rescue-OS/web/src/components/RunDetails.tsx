import { FileCheck2 } from 'lucide-react'
import type { Dataset, Parameters, Receipt } from '@/types/runs'

export function Receipts({ files }: { files: Receipt[] }) {
  return <div className="grid gap-3 xl:grid-cols-2">
    {files.map(file => <section key={file.artifactId} className="min-w-0 space-y-2 rounded-xl border bg-slate-50 p-4 text-sm">
      <h4 className="flex items-center gap-2 font-semibold"><FileCheck2 className="shrink-0 text-primary" size={18} />
        Role {file.role} <span className="break-all">{file.filename}</span>
      </h4>
      <p className="break-words">{file.sizeBytes.toLocaleString()} bytes · {file.source}</p>
      <p className="text-muted-foreground">Received {new Date(file.createdAt).toLocaleString()}</p>
      <p className="text-xs text-muted-foreground">SHA-256</p>
      <code className="block text-xs break-all">{file.sha256}</code>
    </section>)}
  </div>
}

export function PackageInfo({ item }: { item: Dataset }) {
  return <div className="min-w-0 space-y-1 text-sm break-words">
    <p className="font-semibold">{item.datasetId} · v{item.version} · {item.synthetic ? 'Synthetic' : 'Source data'}</p>
    <p>{item.focalSpecies} · {item.region} · {item.units}</p>
    <p className="text-muted-foreground">{item.source} · {item.date} · {item.licence} · {item.sizeBytes.toLocaleString()} bytes</p>
    <p className="text-muted-foreground">{item.citation}</p>
    <code className="block text-xs break-all">SHA-256 {item.sha256}</code>
    {item.reason && <p className="text-amber-800">{item.reason}</p>}
  </div>
}

export function Assumptions({ parameters: p }: { parameters: Parameters }) {
  return <div className="rounded-lg bg-muted p-4 text-sm leading-6">
    <h4 className="font-semibold">Active assumptions</h4>
    <p>{p.founders} founders · {p.generations} generations · {p.trials} trials · Seed {p.seed}</p>
    <p>Baseline ({p.warmingC[0]} °C change) versus +{p.warmingC[1]} °C warming</p>
  </div>
}
