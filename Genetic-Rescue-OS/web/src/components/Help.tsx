import { CircleHelp } from 'lucide-react'
import type { ReactNode } from 'react'

export function Help({ children }: { children: ReactNode }) {
  return <details className="text-sm leading-6 text-muted-foreground">
    <summary className="flex w-fit cursor-pointer items-center gap-2 font-semibold text-primary">
      <CircleHelp size={16} />What does this mean?
    </summary>
    <div className="mt-2 max-w-prose">{children}</div>
  </details>
}
