import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { api } from '../api'
import type { Report } from '../types'
import CheckFailures from './CheckFailures'
import Notice from './Notice'
import ResultRow, { FailuresOfCheck, ResultsTable, passedRows } from './ResultCard'
import type { OpenCheck } from './ResultCard'
import { Figure, plural, tabClass } from './SessionResults'

export interface DeploymentResult {
  name: string
  images: number
  /** The labels of the checks it failed. */
  failed: string[]
  /** What went wrong when it could not be checked. */
  error?: string
  /** The report of its checks, once there is one. */
  reportId?: string | null
  /** What to show of a deployment whose checks have no report. */
  detail?: ReactNode
  /** What can be done about what failed, offered in its row. */
  action?: ReactNode
}

/** The results of the postvalidation of a revision, deployment by deployment — laid out like the results of the checks of the folders:
 * the figures, a message, and the deployments (or the checks) below. */
export default function DeploymentResults({ deployments, banner, byCheck }: {
  deployments: DeploymentResult[]
  banner: { kind: 'success' | 'warning' | 'error'; text: ReactNode } | null
  /** The table of the checks, with how many deployments failed each — given what it needs to open a failed check to the deployments that failed it. */
  byCheck: ReactNode | ((open: OpenCheck) => ReactNode)
}) {
  const [view, setView] = useState<'deployment' | 'check'>('deployment')
  const [onlyProblems, setOnlyProblems] = useState(false)
  const [opened, setOpened] = useState<string | null>(null)

  const [reports, setReports] = useState<Record<string, Report>>({})
  const [viewing, setViewing] = useState<{ name: string; check: string } | null>(null)
  const [openCheck, setOpenCheck] = useState<string | null>(null)
  const ids = deployments.map((d) => d.reportId).filter((id): id is string => Boolean(id)).join('|')
  useEffect(() => {
    let cancelled = false
    for (const id of ids.split('|').filter(Boolean)) {
      api.getReport(id).then((r) => { if (!cancelled) setReports((all) => ({ ...all, [id]: r })) }).catch(() => undefined)
    }
    return () => { cancelled = true }
  }, [ids])
  const reportOf = (d: DeploymentResult) => (d.reportId ? reports[d.reportId] : undefined)
  const failedKeys = (d: DeploymentResult) => { const r = reportOf(d); return r ? Object.keys(r.checks).filter((c) => r.checks[c].failed > 0) : [] }

  const problems = (d: DeploymentResult) => Boolean(d.error) || d.failed.length > 0
  const firstWithProblems = deployments.find(problems)?.name ?? null
  useEffect(() => { if (firstWithProblems) setOpened((o) => o ?? firstWithProblems) }, [firstWithProblems])
  const withProblems = deployments.filter(problems)
  const shown = deployments.filter((d) => !onlyProblems || problems(d))

  const viewed = viewing ? deployments.find((d) => d.name === viewing.name) : undefined
  const viewedReport = viewed ? reportOf(viewed) : undefined
  if (viewing && viewed && viewedReport) {
    return <CheckFailures report={viewedReport} check={viewing.check} parent={viewing.name} onBack={() => setViewing(null)} />
  }

  return (
    <div>
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-4" aria-label="Summary">
        <Figure tone="text-zinc-900 dark:text-zinc-100" value={deployments.length} label="Deployments checked" />
        <Figure tone="text-emerald-600 dark:text-emerald-400" value={deployments.length - withProblems.length} label="Deployments passed" />
        <Figure tone="text-amber-600 dark:text-amber-400" value={withProblems.length} label="With problems" />
        <Figure tone="text-zinc-900 dark:text-zinc-100" value={deployments.reduce((n, d) => n + d.images, 0)} label="Images checked" />
      </div>
      {banner && <Notice role="status" className="mb-4" kind={banner.kind}>{banner.text}</Notice>}

      <div className="flex items-center justify-between gap-3 flex-wrap mb-3">
        <div className="flex gap-2" role="tablist" aria-label="Results by">
          <button type="button" role="tab" aria-selected={view === 'deployment'} className={tabClass(view === 'deployment')} onClick={() => setView('deployment')}>By deployment</button>
          <button type="button" role="tab" aria-selected={view === 'check'} className={tabClass(view === 'check')} onClick={() => setView('check')}>By check</button>
        </div>
        {view === 'deployment' && (
          <label className="flex items-center gap-2 text-sm text-zinc-700 dark:text-zinc-300">
            <input type="checkbox" checked={onlyProblems} onChange={(e) => setOnlyProblems(e.target.checked)} />
            Only deployments with problems
          </label>
        )}
      </div>

      {view === 'check' ? (typeof byCheck === 'function' ? byCheck({
        opened: openCheck,
        onOpen: (c) => setOpenCheck((o) => (o === c ? null : c)),
        detail: (c) => {
          const rows = deployments.flatMap((d) => {
            const report = reportOf(d)
            if (!report || !((report.checks[c]?.failed ?? 0) > 0)) return []
            return [{ name: d.name, images: d.images, message: report.entries.find((e) => e.check === c && e.status === 'failed')?.message ?? `${report.checks[c].failed} failed`,
                      onView: report.checks[c].scope !== 'deployment' ? () => setViewing({ name: d.name, check: c }) : undefined }]
          })
          const label = deployments.map(reportOf).find((r) => r?.checks[c])?.checks[c].label ?? c
          return <FailuresOfCheck check={c} label={label} whose="Deployment" rows={rows} />
        },
      }) : byCheck) : (
        <>
        <ResultsTable whose="Deployment">
          {shown.map((d) => {
            const bad = problems(d)
            const open = opened === d.name
            const report = reportOf(d)
            return (
              <ResultRow key={d.name} name={d.name} open={open} onToggle={() => setOpened(open ? null : d.name)}
                          images={d.images} tone={d.error ? 'error' : bad ? 'warn' : 'ok'}
                          badge={d.error ? 'Not checked' : bad ? `${plural(d.failed.length, 'check', 'checks')} failed` : 'Passed'}
                          failed={[
                            ...(d.error ? [{ key: 'error', label: 'Not checked', message: d.error, error: true }] : []),
                            ...(report
                              ? failedKeys(d).map((c) => ({ key: c, label: report.checks[c].label,
                                  message: report.entries.find((e) => e.check === c && e.status === 'failed')?.message ?? `${report.checks[c].failed} failed`,
                                  onView: report.checks[c].scope !== 'deployment' ? () => setViewing({ name: d.name, check: c }) : undefined }))
                              : d.failed.map((label) => ({ key: label, label, message: '' }))),
                          ]}
                          passed={report ? passedRows(report) : []}
                          reportUrl={d.reportId ? api.reportUrl(d.reportId, 'csv') : null} reportLabel="Download deployment report"
                          emptyText="Every check passed.">
                {!d.reportId && d.detail}
                {d.action}
              </ResultRow>
            )
          })}
        </ResultsTable>
          {shown.length === 0 && <p className="px-4 py-3 text-sm text-zinc-500 dark:text-zinc-400">No deployment has problems.</p>}
        </>
      )}
    </div>
  )
}
