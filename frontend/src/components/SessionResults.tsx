import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { api } from '../api'
import type { Report } from '../types'
import CheckFailures from './CheckFailures'
import Notice from './Notice'
import ResultRow, { FailuresOfCheck, ResultsTable, passedRows } from './ResultCard'
import type { OpenCheck } from './ResultCard'
import { formatRun } from './ValidationDashboard'

export interface FolderResult {
  name: string
  images: number
  /** The report of its check, once there is one. */
  reportId: string | null
  /** What went wrong when the folder could not be checked. */
  error?: string
  /** What to show of a folder whose check has no report (it could not be written). */
  plain?: ReactNode
  /** Whether it has problems — all that is known of a folder whose check has no report. */
  problem: boolean
  /** Whether it goes on to the next steps. */
  included: boolean
}

export function Figure({ tone, value, label }: { tone: string; value: number; label: string }) {
  return (
    <div className="rounded-lg border border-zinc-200 dark:border-zinc-700 px-3 py-2.5">
      <p className={`text-2xl font-bold leading-tight ${tone}`}>{value.toLocaleString('en-US')}</p>
      <p className="text-xs text-zinc-500 dark:text-zinc-400">{label}</p>
    </div>
  )
}

export const plural = (n: number, one: string, many: string) => `${n.toLocaleString('en-US')} ${n === 1 ? one : many}`

export const tabClass = (active: boolean) => `px-3 py-1.5 text-sm font-medium rounded-md ${active ? 'bg-blue-600 text-white' : 'border border-zinc-300 dark:border-zinc-600 text-zinc-700 dark:text-zinc-300'}`

/** The results of the checks of a session, folder by folder: how many passed, which had problems and what they were, and — by check —
 * the table the page has. The folders are units: each is checked on its own. */
export default function SessionResults({ folders, checks, running, banner, byCheck, onLeaveOut, onInclude }: {
  folders: FolderResult[]
  /** The checks that were run — only their failures count. */
  checks: string[]
  running: boolean
  banner: { tone: 'ok' | 'warn' | 'error'; text: ReactNode } | null
  /** The table of the checks, with how many folders failed each — given what it needs to open a failed check to the folders that failed it. */
  byCheck: ReactNode | ((open: OpenCheck) => ReactNode)
  /** Leaves these folders out of the session. */
  onLeaveOut: (names: string[]) => void
  /** Ticks a folder in or out of the session, from its card. */
  onInclude?: (name: string, included: boolean) => void
}) {
  const [reports, setReports] = useState<Record<string, Report | { error: string }>>({})
  const [view, setView] = useState<'folder' | 'check'>('folder')
  const [onlyProblems, setOnlyProblems] = useState(false)
  const [opened, setOpened] = useState<string | null>(null)
  const [viewing, setViewing] = useState<{ name: string; check: string } | null>(null)
  const [openCheck, setOpenCheck] = useState<string | null>(null)

  const ids = folders.map((f) => f.reportId).filter((id): id is string => Boolean(id)).join('|')
  useEffect(() => {
    let cancelled = false
    for (const id of ids.split('|').filter(Boolean)) {
      api.getReport(id)
        .then((r) => { if (!cancelled) setReports((all) => ({ ...all, [id]: r })) })
        .catch((e) => { if (!cancelled) setReports((all) => ({ ...all, [id]: { error: e instanceof Error ? e.message : 'Could not read the report.' } })) })
    }
    return () => { cancelled = true }
  }, [ids])

  const reportOf = (f: FolderResult): Report | null => {
    const r = f.reportId ? reports[f.reportId] : undefined
    return r && !('error' in r) ? r : null
  }
  const failedChecks = (f: FolderResult) => {
    const report = reportOf(f)
    return report ? checks.filter((c) => (report.checks[c]?.failed ?? 0) > 0) : []
  }
  const problems = (f: FolderResult) => Boolean(f.error) || (f.reportId ? failedChecks(f).length > 0 : f.problem)
  const badImages = (f: FolderResult) => reportOf(f)?.totals.images_with_issues ?? 0

  // The first folder with problems is open, to start with.
  const firstWithProblems = folders.find(problems)?.name ?? null
  useEffect(() => { if (!running && firstWithProblems) setOpened((o) => o ?? firstWithProblems) }, [running, firstWithProblems])
  const withProblems = folders.filter(problems)
  const stillIn = withProblems.filter((f) => f.included)
  const lastRun = Object.values(reports).filter((r): r is Report => !('error' in r)).map((r) => r.created_at).sort().pop()
  const shown = folders.filter((f) => !onlyProblems || problems(f))
  const view1 = viewing ? folders.find((f) => f.name === viewing.name) : undefined
  const viewReport = view1 ? reportOf(view1) : null

  if (viewing && viewReport && view1) {
    return <CheckFailures report={viewReport} check={viewing.check} parent={viewing.name} onBack={() => setViewing(null)} />
  }

  const kindOf = { ok: 'success', warn: 'warning', error: 'error' } as const
  const tab = tabClass

  return (
    <div>
      {lastRun && !running && <p className="text-sm text-zinc-500 dark:text-zinc-400 mb-3">Last run {formatRun(lastRun)}</p>}
      {!running && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-4" aria-label="Summary">
          <Figure tone="text-zinc-900 dark:text-zinc-100" value={folders.length} label="Folders checked" />
          <Figure tone="text-emerald-600 dark:text-emerald-400" value={folders.length - withProblems.length} label="Folders passed" />
          <Figure tone="text-amber-600 dark:text-amber-400" value={withProblems.length} label="With problems" />
          <Figure tone="text-zinc-900 dark:text-zinc-100" value={folders.reduce((n, f) => n + (reportOf(f)?.checked ?? f.images), 0)} label="Images checked" />
        </div>
      )}
      {banner && !running && (
        <Notice role="status" className="mb-4" kind={kindOf[banner.tone]}
                action={stillIn.length > 0 && (
                  <button type="button" className="rounded border border-current px-3 py-1.5 text-xs font-medium" onClick={() => onLeaveOut(stillIn.map((f) => f.name))}>Leave them out</button>
                )}>
          {banner.text}
        </Notice>
      )}

      <div className="flex items-center justify-between gap-3 flex-wrap mb-3">
        <div className="flex gap-2" role="tablist" aria-label="Results by">
          <button type="button" role="tab" aria-selected={view === 'folder'} className={tab(view === 'folder')} onClick={() => setView('folder')}>By folder</button>
          <button type="button" role="tab" aria-selected={view === 'check'} className={tab(view === 'check')} onClick={() => setView('check')}>By check</button>
        </div>
        {view === 'folder' && (
          <label className="flex items-center gap-2 text-sm text-zinc-700 dark:text-zinc-300">
            <input type="checkbox" checked={onlyProblems} onChange={(e) => setOnlyProblems(e.target.checked)} />
            Only folders with problems
          </label>
        )}
      </div>

      {view === 'check' ? (typeof byCheck === 'function' ? byCheck({
        opened: openCheck,
        onOpen: (c) => setOpenCheck((o) => (o === c ? null : c)),
        detail: (c) => {
          const rows = folders.flatMap((f) => {
            const report = reportOf(f)
            if (!report || !((report.checks[c]?.failed ?? 0) > 0)) return []
            return [{ name: f.name, images: f.images, included: f.included, onInclude: onInclude && ((v: boolean) => onInclude(f.name, v)),
                      message: report.entries.find((e) => e.check === c && e.status === 'failed')?.message ?? `${report.checks[c].failed} failed`,
                      onView: report.checks[c].scope !== 'deployment' ? () => setViewing({ name: f.name, check: c }) : undefined }]
          })
          const label = folders.map(reportOf).find((r) => r?.checks[c])?.checks[c].label ?? c
          return <FailuresOfCheck check={c} label={label} whose="Folder" rows={rows} />
        },
      }) : byCheck) : (
        <>
        <ResultsTable whose="Folder" include={Boolean(onInclude)}>
          {shown.map((f) => {
            const report = reportOf(f)
            const failed = failedChecks(f)
            const bad = problems(f)
            const open = opened === f.name
            return (
              <ResultRow key={f.name} name={f.name} open={open} onToggle={() => setOpened(open ? null : f.name)}
                          images={f.images} subtitle={!f.included ? 'left out' : undefined}
                          tone={f.error ? 'error' : bad ? 'warn' : 'ok'}
                          badge={f.error ? 'Not checked' : bad && !f.reportId ? 'Problems found' : bad ? `${plural(failed.length, 'check', 'checks')} failed${badImages(f) ? ` · ${plural(badImages(f), 'image', 'images')}` : ''}` : 'Passed'}
                          included={f.included} onInclude={onInclude && ((v) => onInclude(f.name, v))}
                          failed={[
                            ...(f.error ? [{ key: 'error', label: 'Not checked', message: f.error, error: true }] : []),
                            ...(report ? failed.map((c) => ({ key: c, label: report.checks[c].label,
                              message: report.entries.find((e) => e.check === c && e.status === 'failed')?.message ?? `${report.checks[c].failed} failed`,
                              onView: report.checks[c].scope !== 'deployment' ? () => setViewing({ name: f.name, check: c }) : undefined })) : []),
                          ]}
                          passed={report ? passedRows(report, checks) : []}
                          reportUrl={f.reportId ? api.reportUrl(f.reportId, 'csv') : null} reportLabel="Download folder report"
                          emptyText={report && !bad ? 'Every check passed.' : undefined}>
                {!f.reportId && f.plain}
              </ResultRow>
            )
          })}
        </ResultsTable>
          {shown.length === 0 && <p className="px-4 py-3 text-sm text-zinc-500 dark:text-zinc-400">No folder has problems.</p>}
        </>
      )}
    </div>
  )
}
