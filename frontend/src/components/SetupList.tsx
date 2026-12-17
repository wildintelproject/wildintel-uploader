import { useEffect, useRef, useState, type ChangeEvent, type FormEvent } from 'react'
import { flushSync } from 'react-dom'
import { download, readItems, toCsv } from '../csvFile'
import type { Location } from '../types'
import { isValidTimezone } from '../deploymentValidation'
import PickTable, { LabelFrame, PickedTick } from './PickTable'
import { btnOutline, btnPrimary, hintClass, inputClass, labelClass } from '../pages/ImportDeploymentPage'
import { TAB, TABS, TAB_OFF, TAB_ON } from './tabStyles'

export interface SetupField {
  name: string
  label: string
  /** The heading of its column, when its label is too long for one. */
  column?: string
  placeholder?: string
  required?: boolean
  type?: 'text' | 'number' | 'select' | 'zone' | 'check' | 'capacity'
  /** When it does not apply, given what is entered: it is off and cannot be changed. */
  off?: (values: Record<string, string>) => string | null
  options?: { value: string; label: string }[]
  hint?: string
  initial?: string
}

const CAPACITIES = ['32', '64', '128', '256']
/** A capacity written as a number alone is in GB. */
const withUnit = (v: string) => (/^\s*\d+([.,]\d+)?\s*$/.test(v) ? `${v.trim()} GB` : v)
const BOX = 'rounded-xl border border-zinc-200 dark:border-zinc-700'

/** The locations TRAPPER has for the research project, to tick the ones wanted. */
function TrapperLocations({ url, load, entered, onImport }: {
  url: string; load: () => Promise<Location[]>; entered: (id: string) => boolean; onImport: (chosen: Location[]) => void
}) {
  const [items, setItems] = useState<Location[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [asked, setAsked] = useState(0)
  const [chosen, setChosen] = useState<Set<string>>(new Set())

  useEffect(() => {
    let cancelled = false
    setItems(null); setError(null); setChosen(new Set())
    load().then((found) => { if (!cancelled) setItems(found) })
      .catch((e) => { if (!cancelled) setError(e instanceof Error ? e.message : 'Could not reach TRAPPER.') })
    return () => { cancelled = true }
  }, [asked]) // eslint-disable-line react-hooks/exhaustive-deps

  const left = (items ?? []).filter((l) => !entered(l.location_id))
  const key = (l: Location) => String(l.pk)
  const placed = (l: Location) => l.latitude != null && l.longitude != null
  // said before importing: a location linked to TRAPPER cannot be changed afterwards
  const zone = (l: Location) => (l.timezone && isValidTimezone(l.timezone) ? l.timezone : l.timezone ? 'UTC (TRAPPER’s is not known)' : 'UTC (TRAPPER has none)')
  const where = (l: Location) => (placed(l) ? `${l.latitude}, ${l.longitude}` : 'No coordinates in TRAPPER: add it by hand')

  return (
    <div className={`${BOX} space-y-3 p-4`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm font-semibold text-zinc-800 dark:text-zinc-200">Import locations from TRAPPER</p>
        {items && <span className="text-sm text-emerald-700 dark:text-emerald-400">● Connected to <span className="font-mono">{url || 'TRAPPER'}</span></span>}
      </div>
      {!items && !error && <p role="status" className={hintClass}>Connecting to TRAPPER…</p>}
      {error && <div className="flex flex-wrap items-center gap-3"><p role="alert" className="text-sm text-red-600 dark:text-red-400">{error}</p><button type="button" className={btnOutline} onClick={() => setAsked((n) => n + 1)}>Try again</button></div>}
      {items && (
        <>
          <PickTable
            items={left} keyOf={key}
            many={{ selected: chosen, onChange: setChosen, selectable: placed, noun: 'selected' }}
            columns={[
              { label: 'Location id', className: 'px-4 py-3 font-mono text-sm', cell: (l) => l.location_id, sort: (l) => l.location_id },
              { label: 'Name', cell: (l) => l.name || '—', sort: (l) => l.name ?? '' },
              { label: 'Coordinates', className: 'px-4 py-3 font-mono text-xs', cell: where },
              { label: 'Timezone', cell: zone },
            ]}
            searchText={(l) => `${l.location_id} ${l.name ?? ''}`}
            renderLabel={(l, on, press) => (
              <LabelFrame picked={on} name={`the location ${l.location_id}`} onPress={press}>
                <span className="flex items-start justify-between gap-2"><span className="font-mono text-sm font-semibold">{l.location_id}</span>{on && <PickedTick />}</span>
                <span className="mt-1 block text-xs text-zinc-500 dark:text-zinc-400">{l.name ? `${l.name} · ` : ''}{where(l)} · {zone(l)}</span>
              </LabelFrame>)}
            names={{ table: 'TRAPPER locations', search: 'Search the TRAPPER locations', items: 'locations', pick: (l) => `the location ${l.location_id}`, pickPlaceholder: 'Type to pick a location…' }}
            optionLabel={(l) => `${l.location_id}${l.name ? ` · ${l.name}` : ''}`} searchPlaceholder="Search by id or name…"
            empty={left.length ? 'Nothing matches.' : items.length ? 'All its locations are entered.' : 'TRAPPER has no locations of this research project.'}
          />
          <div className="flex justify-end">
            <button type="button" className={btnPrimary} disabled={chosen.size === 0} onClick={() => { onImport(left.filter((l) => chosen.has(key(l)))); setChosen(new Set()) }}>Import selected</button>
          </div>
        </>
      )}
    </div>
  )
}

/** A step of the initial setup that collects things: by hand, from a CSV file — or from TRAPPER —, and what was entered as a table, each row with its way to take it out. Nothing is kept until the review. */
export default function SetupList({ noun, fields, columns = 2, heading, onAdd, rows, onRemove, onContinue, continueLabel = 'Continue', onSkip, trapper }: {
  noun: string
  fields: SetupField[]
  columns?: 2 | 3
  /** The title of the table. */
  heading?: string
  onAdd: (values: Record<string, string>) => string | void
  rows: (Record<string, string> & { key: string })[]
  onRemove: (key: string) => void
  onContinue: () => void
  continueLabel?: string
  onSkip: () => void
  trapper?: { url: string; load: () => Promise<Location[]>; entered: (id: string) => boolean; onImport: (chosen: Location[]) => void }
}) {
  const empty = () => Object.fromEntries(fields.map((f) => [f.name, f.initial ?? '']))
  const [values, setValues] = useState<Record<string, string>>(empty)
  const [error, setError] = useState<string | null>(null)
  const [report, setReport] = useState<string[]>([])
  const [tab, setTab] = useState<'manual' | 'trapper' | 'csv'>('manual')
  const file = useRef<HTMLInputElement>(null)
  const gone = useRef(false)   // the step was left: a file still being read enters nothing
  useEffect(() => { gone.current = false; return () => { gone.current = true } }, [])
  const ready = fields.every((f) => !f.required || values[f.name].trim() !== '')

  // the newest onAdd: the rows of a file are entered one after another, and each has to see the ones before it
  const latestAdd = useRef(onAdd)
  latestAdd.current = onAdd
  const enter = (entered: Record<string, string>) =>
    latestAdd.current(Object.fromEntries(fields.map((f) => [f.name, f.type === 'capacity' ? withUnit(entered[f.name]) : entered[f.name]])))
  const said = (e: unknown) => (e instanceof Error ? e.message : `The ${noun} could not be entered.`)

  /** The rows of a CSV file are entered one by one, as the form enters them: the columns are found by the name or the label of the fields; what is wrong is said and left out. */
  async function readCsv(chosen: File) {
    setError(null); setReport([])
    let text: string
    try { text = await chosen.text() } catch {
      if (!gone.current) setError(`${chosen.name} could not be read: choose or drop it again.`)
      return
    }
    if (gone.current) return
    const { items, problems, rows: at } = readItems<Record<string, string | null>>(text, fields.map((f) => ({ key: f.name, label: f.label, strict: f.required || f.type === 'select', kind: f.type === 'select' ? 'select' : f.type === 'check' ? 'bool' : undefined, options: f.options })), empty(), noun)
    const lines = [...problems]
    let entered = 0
    for (const [i, item] of items.entries()) {
      try {
        flushSync(() => { enter(Object.fromEntries(fields.map((f) => [f.name, item[f.name] ?? f.initial ?? ''])) as Record<string, string>) })
        entered += 1
      } catch (err) {
        lines.push(`Row ${at[i]}: ${said(err)}`)
      }
    }
    setReport([`${entered} ${noun}${entered === 1 ? '' : 's'} entered from ${chosen.name}.`, ...lines])
  }

  function chooseFile(e: ChangeEvent<HTMLInputElement>) {
    const chosen = e.target.files?.[0]
    e.target.value = ''
    if (chosen) void readCsv(chosen)
  }

  function submit(e: FormEvent) {
    e.preventDefault()
    if (!ready) return
    setError(null)
    try {
      enter(values)
      setValues(empty())
    } catch (err) {
      setError(said(err))
    }
  }

  /** Going on with something typed and not added: it is added when it is complete, and said when it is not — what is typed is never lost without a word. */
  function goOn() {
    // only what is typed counts: a choice of a list or a box ticked is not something the user expects to be added on its own
    const typed = fields.some((f) => f.type !== 'check' && f.type !== 'select' && values[f.name].trim() !== '' && values[f.name] !== (f.initial ?? ''))
    if (!typed) { onContinue(); return }
    setTab('manual')   // what is said of it is about its fields
    if (!ready) { setError(`You typed a ${noun} but did not add it: complete it and add it, or clear it.`); return }
    try {
      enter(values)
    } catch (err) {
      setError(said(err))
      return
    }
    setValues(empty())
    setError(null)
    onContinue()
  }

  const downloadTemplate = () => download(`${noun.replace(' ', '_')}s_template.csv`, toCsv([fields.map((f) => f.name)]))
  const set = (name: string, value: string) => setValues((v) => ({ ...v, [name]: value }))
  const tabs = [['manual', 'Manual entry'], ...(trapper ? [['trapper', 'From TRAPPER']] : []), ['csv', 'Import from CSV']] as [typeof tab, string][]
  const add = <button type="submit" className={btnOutline} disabled={!ready}><span aria-hidden="true" className="mr-2 text-emerald-500">+</span>Add {noun}</button>
  const boxes = fields.filter((f) => f.type === 'check')
  // the fields of three columns share a row of six: the first two halves, the rest thirds (a location), or all thirds
  const inputs = fields.filter((f) => f.type !== 'check')
  const span = (i: number) => (columns === 2 || (inputs.length === 5 && i < 2) ? 'sm:col-span-3' : 'sm:col-span-2')

  return (
    <div>
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div role="group" aria-label={`How to enter the ${noun}s`} className={TABS}>
          {tabs.map(([key, label]) => <button key={key} type="button" aria-pressed={tab === key} className={`${TAB} ${tab === key ? TAB_ON : TAB_OFF}`} onClick={() => setTab(key)}>{label}</button>)}
        </div>
        <button type="button" className="text-sm font-semibold text-blue-600 dark:text-blue-400 hover:underline" onClick={downloadTemplate}><span aria-hidden="true">⤓ </span>Download template (.csv)</button>
      </div>
      <input ref={file} type="file" accept=".csv,text/csv" className="sr-only" aria-label={`CSV file of ${noun}s`} tabIndex={-1} onChange={chooseFile} />
      {tab === 'csv' && (
        <div onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); const dropped = e.dataTransfer.files[0]; if (dropped) void readCsv(dropped) }}
             className="flex flex-col items-center gap-2 rounded-2xl border border-dashed border-zinc-300 dark:border-zinc-600 p-8 text-center">
          <span aria-hidden="true" className="flex h-12 w-12 items-center justify-center rounded-full border border-zinc-200 dark:border-zinc-700 text-xl text-blue-600 dark:text-blue-400">⤒</span>
          <p className="font-semibold text-zinc-800 dark:text-zinc-100">Drop your CSV file here</p>
          <p className={hintClass}>A UTF-8 file with the columns of the template.</p>
          <div className="mt-2 flex flex-wrap justify-center gap-2">
            <button type="button" className={btnPrimary} onClick={() => file.current?.click()}>Choose a CSV file</button>
            <button type="button" className={btnOutline} onClick={downloadTemplate}>Download template</button>
          </div>
        </div>
      )}
      {tab === 'trapper' && trapper && <TrapperLocations {...trapper} />}
      <form hidden={tab !== 'manual'} onSubmit={submit} className="grid grid-cols-1 gap-4 sm:grid-cols-6" aria-label={`Add a ${noun}`}>
        {inputs.map((f, i) => (
          <div key={f.name} className={span(i)}>
            <label className={labelClass} htmlFor={`setup-${noun}-${f.name}`}>{f.label}{f.required ? ' *' : ''}</label>
            {f.type === 'select' ? (
              <select id={`setup-${noun}-${f.name}`} className={inputClass} value={values[f.name]} onChange={(e) => set(f.name, e.target.value)}>
                {f.options?.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
              </select>
            ) : (
              <div className="relative">
                <input id={`setup-${noun}-${f.name}`} className={`${inputClass} ${f.type === 'capacity' ? 'pr-12' : ''}`} type={f.type === 'number' ? 'number' : 'text'} step={f.type === 'number' ? 'any' : undefined}
                       placeholder={f.placeholder} list={f.type === 'zone' ? 'setup-zones' : undefined} value={values[f.name]} onChange={(e) => set(f.name, e.target.value)} />
                {f.type === 'capacity' && /^[\d.,\s]*$/.test(values[f.name]) && <span aria-hidden="true" className="pointer-events-none absolute inset-y-0 right-3 flex items-center font-mono text-xs font-semibold text-zinc-500 dark:text-zinc-400">GB</span>}
              </div>
            )}
            {f.type === 'capacity' && (
              <div className="mt-1.5 flex gap-1.5">
                {CAPACITIES.map((c) => <button key={c} type="button" aria-label={`${c} GB`} className="rounded-md border border-zinc-200 dark:border-zinc-700 px-2 py-0.5 font-mono text-xs text-zinc-600 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-800" onClick={() => set(f.name, c)}>{c}</button>)}
              </div>
            )}
            {f.hint && <p className={hintClass}>{f.hint}</p>}
          </div>
        ))}
        {boxes.length === 0 ? <div className="flex justify-end sm:col-span-6">{add}</div> : (
          <div className={`${BOX} flex flex-wrap items-center justify-between gap-3 p-4 sm:col-span-6`}>
            {boxes.map((f) => (
              <label key={f.name} className="flex items-start gap-3 text-sm font-semibold text-zinc-800 dark:text-zinc-100">
                <input type="checkbox" className="mt-0.5 h-4 w-4" checked={!f.off?.(values) && values[f.name] === 'yes'} disabled={!!f.off?.(values)} onChange={(e) => set(f.name, e.target.checked ? 'yes' : '')} />
                <span>{f.label}{f.off?.(values) && <span className="block text-xs font-normal text-zinc-500 dark:text-zinc-400">{f.off(values)}</span>}</span>
              </label>
            ))}
            {add}
          </div>
        )}
      </form>
      {error && <p role="alert" className="mt-3 text-sm text-red-600 dark:text-red-400">{error}</p>}
      {report.length > 0 && (
        <div role="status" className="mt-3 text-sm text-zinc-700 dark:text-zinc-300">
          <p>{report[0]}</p>
          {report.length > 1 && <ul className="mt-1 list-disc pl-5 text-amber-700 dark:text-amber-400">{report.slice(1).map((r) => <li key={r}>{r}</li>)}</ul>}
        </div>
      )}
      <div className={`${BOX} mt-5 overflow-x-auto`}>
        <p className="flex justify-between border-b border-zinc-200 dark:border-zinc-700 px-4 py-3 text-sm font-semibold text-zinc-800 dark:text-zinc-100">
          {heading ?? `Added ${noun}s`} <span className="font-mono font-normal text-zinc-500 dark:text-zinc-400">{rows.length} record{rows.length === 1 ? '' : 's'}</span>
        </p>
        <table aria-label={`The ${noun}s entered`} className="w-full text-left text-sm">
          <thead className="text-xs uppercase tracking-wide text-zinc-500 dark:text-zinc-400">
            <tr>{fields.map((f) => <th key={f.name} scope="col" className="px-4 py-3">{f.column ?? f.label}</th>)}<th scope="col" className="px-4 py-3 text-right">Action</th></tr>
          </thead>
          <tbody className="text-zinc-800 dark:text-zinc-100">
            {rows.length === 0 && <tr className="border-t border-zinc-200 dark:border-zinc-700"><td colSpan={fields.length + 1} className="px-4 py-8 text-center text-zinc-500 dark:text-zinc-400">None added yet. Use the form above, import a CSV file, or skip this step.</td></tr>}
            {rows.map((row) => (
              <tr key={row.key} className="border-t border-zinc-200 dark:border-zinc-700">
                {fields.map((f) => <td key={f.name} className="px-4 py-2.5">{row[f.name] || '—'}</td>)}
                <td className="px-4 py-2.5 text-right"><button type="button" aria-label={`Remove ${row.key}`} className="text-zinc-500 hover:text-red-600 dark:hover:text-red-400" onClick={() => onRemove(row.key)}>×</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="mt-5 flex flex-row-reverse justify-between gap-2 border-t border-zinc-200 dark:border-zinc-700 pt-4">
        <button type="button" className={btnPrimary} onClick={goOn}>{continueLabel}<span aria-hidden="true"> →</span></button>
        {rows.length === 0 && <button type="button" className={btnOutline} onClick={onSkip}>Skip this step</button>}
      </div>
    </div>
  )
}
