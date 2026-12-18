import { Check, CircleDashed, Save } from 'lucide-react'
import { useWorkspace } from '@/hooks/useCases'
import { fields, labels, type Field } from '@/types/cases'
import { Help } from '@/components/Help'
import { Button } from '@/components/ui/button'
import { cn } from '@/utils/cn'
import { Link } from 'react-router-dom'

const hints: Record<Field, string> = {
  name: 'Give your case a short title',
  speciesA: 'Species to compare',
  livingRelativeB: 'Related living species',
  focalSpecies: 'Species under study',
  studyArea: 'Region or landscape',
}

export function Setup() {
  const { current, form, setForm, missing, dirty, save, busy } = useWorkspace()
  const count = fields.length - missing.length
  return <div className="grid items-start gap-7 xl:grid-cols-[minmax(0,1fr)_280px]">
    <form className="min-w-0 space-y-6" onSubmit={e => { e.preventDefault(); void save() }}>
      <div>
        <h2 className="text-xl font-bold tracking-tight">Case setup</h2>
        <p className="mt-1 text-sm leading-6 text-muted-foreground">Save a draft with any field. You can finish it during this guest session.</p>
      </div>
      <fieldset disabled={busy} className="grid min-w-0 gap-5 sm:grid-cols-2">
        <legend className="sr-only">Research details</legend>
        {fields.map(field => <label key={field} className={cn('grid min-w-0 gap-2 text-sm font-semibold', field === 'name' && 'sm:col-span-2')}>
          {labels[field]}
          <input maxLength={160} name={field} value={form[field]} placeholder={hints[field]}
            autoComplete="off" className="w-full rounded-lg border border-slate-300 bg-white px-3.5 py-3 text-base font-normal placeholder:text-slate-500 focus:border-primary"
            onChange={e => setForm({ ...form, [field]: e.target.value })} />
        </label>)}
      </fieldset>
      <Help>
        Species A is the first species in the comparison. Living relative B is its comparison partner.
        The focal species is the one you want to study in the selected area. Use a broad area to avoid
        exposing precise locations.
      </Help>
      <div className="mobile-action flex flex-wrap items-center gap-4 sm:border-t sm:pt-5">
        <Button type="submit" disabled={busy || (!dirty && !!current) || !count} className="px-6">
          <Save size={17} />{busy ? 'Working…' : current ? 'Save changes' : 'Save case'}
        </Button>
        <span className="text-sm text-muted-foreground max-sm:hidden">{dirty ? 'Unsaved changes' :
          current ? 'All changes saved' : 'Enter at least one field'}</span>
      </div>
    </form>
    <aside className="space-y-4 rounded-xl border p-5">
      <div className="flex justify-between gap-2 font-semibold">
        <h2>Setup progress</h2><span className="text-primary">{count} of {fields.length}</span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-muted" role="progressbar" aria-label="Fields complete"
        aria-valuenow={count} aria-valuemin={0} aria-valuemax={fields.length}>
        <div className="h-full rounded-full bg-primary" style={{ width: (100 * count / fields.length) + '%' }} />
      </div>
      <h3 className="text-sm font-semibold">{missing.length ? 'Missing inputs' : 'All inputs entered'}</h3>
      {missing.length ? <ul className="space-y-3">
        {missing.map(field => <li key={field}>
          <button type="button" className="flex cursor-pointer items-center gap-2 text-sm text-muted-foreground hover:text-primary"
            onClick={() => document.getElementsByName(field)[0]?.focus()}>
            <CircleDashed size={16} />{labels[field]}
          </button>
        </li>)}
      </ul> : <p className="flex items-center gap-2 text-sm text-primary"><Check size={16} />{dirty ? 'Ready to save' : 'Setup saved'}</p>}
      <p className="border-t pt-4 text-sm leading-6 text-muted-foreground">Saving edits leaves earlier run snapshots unchanged.</p>
      {current && !dirty && <Button asChild><Link to="/genome">Register files &amp; run</Link></Button>}
    </aside>
  </div>
}
