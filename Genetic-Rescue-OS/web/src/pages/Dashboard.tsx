import { ArrowRight, FolderOpen, FolderPlus, ShieldCheck, Clock3 } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Help } from '@/components/Help'
import { Helix } from '@/components/Helix'
import { SystemStatus } from '@/components/SystemStatus'
import { useWorkspace, type useCases } from '@/hooks/useCases'
import { caseTitle, fields } from '@/types/cases'
import { Link } from 'react-router-dom'

export function Dashboard({ landing }: { landing?: ReturnType<typeof useCases> }) {
  const context = useWorkspace()
  const { start, busy, open, items, guest, current } = landing ?? context
  return <>
    {!guest && <section className="relative overflow-hidden rounded-3xl border border-teal-100 bg-linear-to-r from-[#f4fafb] to-[#ddf5ef] p-6 sm:p-10 lg:p-14">
      <Helix />
      <div className="relative max-w-2xl space-y-5 md:w-[57%]">
        <p className="text-xs font-bold tracking-[0.18em] text-primary uppercase">Conservation genomics</p>
        <h1 className="text-4xl leading-[1.09] font-bold tracking-tight lg:text-5xl">Research workspace</h1>
        <p className="max-w-md text-base leading-7 text-muted-foreground sm:text-lg">
          Open a research case, name the species you want to compare and define your study area.
        </p>
        <div className="mobile-action pt-2">
          <Button className="px-6 py-3 text-base" disabled={busy} onClick={start}>
            {busy ? 'Connecting…' : 'Start Judge Demo'}<ArrowRight size={19} />
          </Button>
        </div>
        <p className="flex items-center gap-2 text-sm font-medium text-muted-foreground">
          <ShieldCheck size={17} />Private guest session · No account needed
        </p>
      </div>
    </section>}
    <div className="grid items-start gap-8 lg:grid-cols-[minmax(0,1fr)_310px]">
      {guest ? <section className="min-w-0 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-xl font-bold tracking-tight">Your cases</h2>
          <div className="mobile-action">
            <Button disabled={busy} onClick={() => open()}><FolderPlus size={18} />New case</Button>
          </div>
        </div>
        {items.length ? <div className="overflow-x-auto rounded-xl border" role="region" tabIndex={0} aria-label="Saved cases">
          <table className="w-full min-w-[530px] text-left text-sm">
            <thead className="bg-slate-50 text-muted-foreground"><tr>
              {['Case', 'Inputs', 'Last saved', 'Action'].map(name => <th key={name} className="p-4">{name}</th>)}
            </tr></thead>
            <tbody>{items.map(item => <tr key={item.caseId} className="border-t">
              <th scope="row" className="max-w-60 truncate p-4 font-semibold" title={caseTitle(item)}>{caseTitle(item)}</th>
              <td className="whitespace-nowrap p-4">{fields.filter(field => item[field]).length} of 5</td>
              <td className="whitespace-nowrap p-4">{new Date(item.updatedAt).toLocaleString([], { dateStyle: 'short', timeStyle: 'short' })}</td>
              <td className="pr-3"><Button variant="ghost" className="text-primary" disabled={busy}
                aria-label={'Open ' + caseTitle(item)} onClick={() => open(item.caseId)}><FolderOpen size={16} />Open</Button></td>
            </tr>)}</tbody>
          </table>
        </div> : <p className="rounded-xl border p-6 text-muted-foreground">No saved cases. Enter a case detail in Setup and save it here.</p>}
        <Button asChild variant="ghost" className="text-primary"><Link to={current ? '/projects' : '/projects/new'}>Return to setup<ArrowRight size={16} /></Link></Button>
      </section> : <section className="space-y-5 p-2">
        <h2 className="text-xl font-bold tracking-tight">Inside the demo</h2>
        <div className="grid gap-5 sm:grid-cols-2">
          <div className="space-y-2">
            <FolderOpen className="text-primary" />
            <h3 className="font-semibold">Set up a case</h3>
            <p className="text-sm leading-6 text-muted-foreground">Enter what you know. Save a draft and switch between cases as you work.</p>
          </div>
          <div className="space-y-2">
            <Clock3 className="text-primary" />
            <h3 className="font-semibold">Temporary access</h3>
            <p className="text-sm leading-6 text-muted-foreground">Cases are available until you log out or the session expires. Use non-sensitive details.</p>
          </div>
        </div>
        <Help>A case groups the species and place for one research question. Register inputs and queue a run in Genome. Engines without an implementation report a blocked state.</Help>
      </section>}
      <SystemStatus />
    </div>
  </>
}
