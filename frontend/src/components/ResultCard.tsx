import { useState } from 'react'
import type { ReactNode } from 'react'
import { StatusIcon } from './Notice'
import { OpenCell } from './DashboardParts'
import { plural } from './SessionResults'
import type { Report } from '../types'

/** A check that failed, or why the folder could not be checked. */
export interface FailedRow {
  key: string
  label: string
  message: string
  /** It could not be checked at all: told in red. */
  error?: boolean
  /** Opens the images that failed it. */
  onView?: () => void
}

/** A check that passed, and what it found. */
export interface PassedRow {
  key: string
  label: string
  message: string
}

export type Tone = 'ok' | 'warn' | 'error'

const BADGE: Record<Tone, string> = {
  ok: 'border-emerald-300 bg-emerald-50 text-emerald-700 dark:border-emerald-500/50 dark:bg-emerald-500/10 dark:text-emerald-300',
  warn: 'border-amber-300 bg-amber-50 text-amber-800 dark:border-amber-500/50 dark:bg-amber-500/10 dark:text-amber-300',
  error: 'border-red-300 bg-red-50 text-red-700 dark:border-red-500/50 dark:bg-red-500/10 dark:text-red-300',
}
const ICON: Record<Tone, string> = { ok: 'text-emerald-500', warn: 'text-amber-500', error: 'text-red-500' }
const smallButton = 'rounded-md border border-zinc-300 dark:border-zinc-600 bg-white dark:bg-zinc-800 px-3 py-1.5 text-sm font-semibold text-zinc-800 dark:text-zinc-100 hover:bg-zinc-100 dark:hover:bg-zinc-700 transition-colors'

/** The checks of a report that passed — of those asked for, or all of them —, each with what it found: the message of a check of the
 * deployment, or how many images it looked at. */
export function passedRows(report: Report, keys: string[] = Object.keys(report.checks)): PassedRow[] {
  return keys.filter((c) => report.checks[c] && report.checks[c].failed === 0).map((c) => {
    const check = report.checks[c]
    const said = report.entries.find((e) => e.check === c && e.status === 'ok')?.message
    return { key: c, label: check.label, message: said ?? (check.scope === 'images' && check.ok > 0 ? `All ${plural(check.ok, 'image', 'images')} passed.` : 'Passed.') }
  })
}

const TH = 'px-4 py-3 font-semibold'
const HEAD = 'border-b border-zinc-200 dark:border-zinc-800 bg-zinc-100/80 dark:bg-zinc-950/60 text-xs uppercase tracking-wider text-zinc-500 dark:text-zinc-400'
const BODY = 'divide-y divide-zinc-200 dark:divide-zinc-800/60 font-medium'

/** The folders — or the deployments — and how their checks went, as a table of one row each, laid out like the table of the checks: each row
 * opens, on black, to a table of its checks. */
export function ResultsTable({ whose, include, children }: {
  /** What a row is: "Folder", "Deployment". */
  whose: string
  /** Whether the rows have a box to keep them or leave them out. */
  include?: boolean
  children: ReactNode
}) {
  return (
    <section aria-label={`Results by ${whose.toLowerCase()}`} className="overflow-hidden rounded-2xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900 shadow-xl">
      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-sm">
          <thead className={HEAD}>
            <tr>
              <th scope="col" className="w-10"><span className="sr-only">Open</span></th>
              {include && <th scope="col" className={`${TH} text-center w-20`}>Include</th>}
              <th scope="col" className={`${TH} w-12`}><span className="sr-only">Status</span></th>
              <th scope="col" className={`${TH} text-left`}>{whose}</th>
              <th scope="col" className={`${TH} text-left`}>Images</th>
              <th scope="col" className={`${TH} text-right`}>Result</th>
            </tr>
          </thead>
          <tbody className={BODY}>{children}</tbody>
        </table>
      </div>
    </section>
  )
}

/** A folder — or a deployment — and how its checks went: a row of the table of the results, that opens to the checks it failed and, asked for,
 * those it passed. */
export default function ResultRow({ name, subtitle, images, tone, badge, open, onToggle, included, onInclude, failed, passed, reportUrl, reportLabel, emptyText, children }: {
  name: string
  /** Said under its name: that it was left out. */
  subtitle?: ReactNode
  images: number
  tone: Tone
  badge: string
  open: boolean
  onToggle: () => void
  /** Whether it goes on to the next steps — with `onInclude`, a box to tick says it and changes it. */
  included?: boolean
  onInclude?: (included: boolean) => void
  failed: FailedRow[]
  passed: PassedRow[]
  reportUrl?: string | null
  reportLabel: string
  /** Said when no check failed. */
  emptyText?: string
  /** What else is shown of it — what is known of one with no report. */
  children?: ReactNode
}) {
  const [showPassed, setShowPassed] = useState(false)
  const rows = showPassed ? passed : []
  const columns = onInclude ? 6 : 5
  return (
    <>
      <tr className={`transition-colors hover:bg-zinc-100/70 dark:hover:bg-zinc-800/60 ${included === false ? 'opacity-60' : ''}`}>
        <OpenCell open={open} label={`${open ? 'Close' : 'Open'} ${name}`} onToggle={onToggle} />
        {onInclude && (
          <td className="px-4 py-3 text-center">
            <input type="checkbox" className="h-4 w-4" aria-label={`Go on with ${name}`} checked={included !== false} onChange={(e) => onInclude(e.target.checked)} />
          </td>
        )}
        <td className="pl-4 py-3 text-center"><StatusIcon kind={tone === 'ok' ? 'success' : tone === 'error' ? 'error' : 'warning'} className={`h-5 w-5 inline ${ICON[tone]}`} /></td>
        <td className="px-4 py-3">
          <span className="block font-mono font-semibold text-zinc-900 dark:text-zinc-100">{name}</span>
          {subtitle && <span className="block text-xs text-zinc-500 dark:text-zinc-400">{subtitle}</span>}
        </td>
        <td className="px-4 py-3 text-zinc-500 dark:text-zinc-400 whitespace-nowrap">{plural(images, 'image', 'images')}</td>
        <td className="px-4 py-3 text-right">
          <span className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${BADGE[tone]}`}>{badge}</span>
        </td>
      </tr>
      {open && (
        <tr>
          <td colSpan={columns} className="bg-zinc-200/70 dark:bg-black px-6 py-5 sm:pl-16">
            <div className="overflow-hidden rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900">
              <div className="flex items-center justify-between gap-3 flex-wrap px-4 py-3 border-b border-zinc-200 dark:border-zinc-800">
                <p className="text-sm text-zinc-500 dark:text-zinc-400">Checks of <span className="font-mono font-semibold text-zinc-900 dark:text-zinc-100">{name}</span></p>
                <div className="flex gap-2">
                  {reportUrl && <a className={smallButton} href={reportUrl} download>{reportLabel}</a>}
                  {passed.length > 0 && (
                    <button type="button" className={smallButton} aria-expanded={showPassed} onClick={() => setShowPassed((v) => !v)}>
                      {showPassed ? `Hide ${plural(passed.length, 'passed check', 'passed checks')}` : `Show all ${plural(failed.length + passed.length, 'check', 'checks')}`}
                    </button>
                  )}
                </div>
              </div>
              {failed.length + rows.length > 0 ? (
                <div className="overflow-x-auto">
                  <table className="w-full border-collapse text-sm" aria-label={`Problems of ${name}`}>
                    <thead className={HEAD}>
                      <tr>
                        <th scope="col" className={`${TH} text-left`}>Check</th>
                        <th scope="col" className={`${TH} text-left`}>Detail</th>
                        <th scope="col" className={`${TH} text-center`}>Status</th>
                        <th scope="col" className={`${TH} text-right`}>Action</th>
                      </tr>
                    </thead>
                    <tbody className={BODY}>
                      {failed.map((f) => (
                        <tr key={f.key} className="align-middle">
                          <td className={`px-4 py-3 font-semibold ${f.error ? 'text-red-600 dark:text-red-400' : 'text-zinc-900 dark:text-zinc-100'}`}>{f.label}</td>
                          <td className={`px-4 py-3 ${f.error ? 'text-red-600 dark:text-red-400' : 'text-amber-700 dark:text-amber-400'}`}>{f.message}</td>
                          <td className="px-4 py-3 text-center"><span className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${BADGE[f.error ? 'error' : 'warn']}`}>{f.error ? 'Not checked' : 'Failed'}</span></td>
                          <td className="px-4 py-3 text-right whitespace-nowrap">
                            {f.onView && <button type="button" className={smallButton} aria-label={`View the images of ${f.label} in ${name}`} onClick={f.onView}>View the images</button>}
                          </td>
                        </tr>
                      ))}
                      {rows.map((p) => (
                        <tr key={p.key} className="align-middle">
                          <td className="px-4 py-3 font-semibold text-zinc-900 dark:text-zinc-100">{p.label}</td>
                          <td className="px-4 py-3 text-zinc-500 dark:text-zinc-400">{p.message}</td>
                          <td className="px-4 py-3 text-center"><span className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${BADGE.ok}`}>Passed</span></td>
                          <td />
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : emptyText && <p className="px-4 py-3 text-sm text-zinc-600 dark:text-zinc-400">{emptyText}</p>}
              {children && <div className="px-4 py-3 border-t border-zinc-200 dark:border-zinc-800">{children}</div>}
            </div>
          </td>
        </tr>
      )}
    </>
  )
}

/** Where a check failed and why — a row for each folder or deployment —, under the check in the table of the checks: a table of its own, of
 * the colours of the table it opens in, on the black of the row that opened. */
export function FailuresOfCheck({ check, label, whose, rows }: {
  check: string
  label: string
  /** What each row is: "Folder", "Deployment". */
  whose: string
  rows: { name: string; images?: number; message: string; onView?: () => void; included?: boolean; onInclude?: (included: boolean) => void }[]
}) {
  const withBox = rows.some((r) => r.onInclude)
  const th = 'px-4 py-3 font-semibold'
  return (
    <div className="overflow-hidden rounded-xl border border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-900">
      <p className="px-4 py-3 text-sm text-zinc-500 dark:text-zinc-400 border-b border-zinc-200 dark:border-zinc-800">
        Affected {whose.toLowerCase()}s for <span className="font-semibold text-zinc-900 dark:text-zinc-100">{label}</span>
      </p>
      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-sm" aria-label={`Where ${label} failed`} data-check={check}>
          <thead className="border-b border-zinc-200 dark:border-zinc-800 bg-zinc-100/80 dark:bg-zinc-950/60 text-xs uppercase tracking-wider text-zinc-500 dark:text-zinc-400">
            <tr>
              {withBox && <th scope="col" className={`${th} text-center w-20`}>Include</th>}
              <th scope="col" className={`${th} text-left`}>{whose}</th>
              <th scope="col" className={`${th} text-left`}>Images</th>
              <th scope="col" className={`${th} text-left`}>Detail</th>
              <th scope="col" className={`${th} text-center`}>Status</th>
              <th scope="col" className={`${th} text-right`}>Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-zinc-200 dark:divide-zinc-800/60 font-medium">
            {rows.map((row) => (
              <tr key={row.name} className={`align-middle ${row.included === false ? 'opacity-60' : ''}`}>
                {withBox && (
                  <td className="px-4 py-3 text-center">
                    {row.onInclude && <input type="checkbox" className="h-4 w-4" aria-label={`Go on with ${row.name}`} checked={row.included !== false} onChange={(e) => row.onInclude!(e.target.checked)} />}
                  </td>
                )}
                <td className="px-4 py-3 font-mono font-semibold text-zinc-900 dark:text-zinc-100">{row.name}</td>
                <td className="px-4 py-3 text-zinc-500 dark:text-zinc-400 whitespace-nowrap">{row.images !== undefined ? plural(row.images, 'image', 'images') : '—'}</td>
                <td className="px-4 py-3 text-amber-700 dark:text-amber-400">{row.message}</td>
                <td className="px-4 py-3 text-center"><span className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${BADGE.warn}`}>Failed</span></td>
                <td className="px-4 py-3 text-right whitespace-nowrap">
                  {row.onView && <button type="button" className={smallButton} aria-label={`View the images of ${label} in ${row.name}`} onClick={row.onView}>View the images</button>}
                </td>
              </tr>
            ))}
            {rows.length === 0 && <tr><td colSpan={6} className="px-4 py-3 text-zinc-500 dark:text-zinc-400">What went wrong is in the report of each one.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  )
}

/** What the table of the checks is given to open a failed check: which one is open, how to open one, and what it opens to. */
export interface OpenCheck {
  opened: string | null
  onOpen: (check: string) => void
  detail: (check: string) => ReactNode
}
