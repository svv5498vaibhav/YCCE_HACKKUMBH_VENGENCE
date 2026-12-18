import { ArrowLeft } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Help } from '@/components/Help'
import { Button } from '@/components/ui/button'
import { useWorkspace } from '@/hooks/useCases'
import type { results } from '@/navigation'

export function Placeholder({ module }: { module?: typeof results }) {
  const { current, missing, run } = useWorkspace()
  const Icon = module?.icon
  return <section className="space-y-5">
    <h2 className="text-xl font-bold">{module?.title ?? 'Page not found'}</h2>
    <div className="space-y-4 rounded-xl border p-7">
      {Icon && <Icon size={28} className="text-primary" />}
      <h3 className="text-lg font-semibold">{module?.empty ?? 'This page does not exist.'}</h3>
      {module && <>
        <p className="text-muted-foreground">{current
          ? 'This module has no measurements for the selected case.' : 'Save a case in Setup to keep your research details.'}</p>
        {run && <Link className="font-semibold text-primary" to="/results">View run details →</Link>}
        <Help>{module.detail}</Help>
      </>}
      <div className="mobile-action">
        <Button asChild><Link to={current ? '/projects' : '/projects/new'}>
          <ArrowLeft size={16} />{missing.length ? 'Continue setup' : 'Review setup'}
        </Link></Button>
      </div>
    </div>
  </section>
}
