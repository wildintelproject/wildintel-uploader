import { useEffect, useState } from 'react'
import { api } from '../api'
import type { ImportEvent, Report } from '../types'
import CheckFailures from './CheckFailures'
import ResultRow, { ResultsTable, passedRows } from './ResultCard'
import type { FailedRow, Tone } from './ResultCard'
import { plural } from './SessionResults'

/** How the preparation of a deployment went: what it said as it went, whether it ended, and what it ended with. */
export interface Preparation {
  events: ImportEvent[]
  done: boolean
  error?: string
  processed?: number
  skipped?: number
  reportId?: string | null
}

/** The preparation of the deployments of a revision, laid out like the results of the checks: a row for each deployment — its images and how
 * it went —, that opens to the checks of its report. */
export default function PreparationResults({ deployments, did }: {
  deployments: { name: string; images: number; run?: Preparation }[]
  /** What was done to the images: "renamed, resized and tagged". */
  did: string
}) {
  const [reports, setReports] = useState<Record<string, Report>>({})
  const [opened, setOpened] = useState<string | null>(null)
  const [viewing, setViewing] = useState<{ name: string; check: string } | null>(null)

  const ids = deployments.map((d) => d.run?.reportId).filter((id): id is string => Boolean(id)).join('|')
  useEffect(() => {
    let cancelled = false
    for (const id of ids.split('|').filter(Boolean)) {
      api.getReport(id).then((r) => { if (!cancelled) setReports((all) => ({ ...all, [id]: r })) }).catch(() => undefined)
    }
    return () => { cancelled = true }
  }, [ids])
  const reportOf = (run?: Preparation) => (run?.reportId ? reports[run.reportId] : undefined)

  // The first deployment with a problem is open, to start with: what went wrong is seen without looking for it.
  const firstWithProblems = deployments.find(({ run }) => (run?.error && !run.done) || (run?.done && (run.skipped ?? 0) > 0))?.name ?? null
  useEffect(() => { if (firstWithProblems) setOpened((o) => o ?? firstWithProblems) }, [firstWithProblems])

  const viewed = viewing ? deployments.find((d) => d.name === viewing.name) : undefined
  const viewedReport = reportOf(viewed?.run)
  if (viewing && viewedReport) {
    return <CheckFailures report={viewedReport} check={viewing.check} parent={viewing.name} onBack={() => setViewing(null)} />
  }

  return (
    <ResultsTable whose="Deployment">
      {deployments.map(({ name, images, run }) => {
        const report = reportOf(run)
        const last = run && [...run.events].reverse().find((e) => e.type === 'copy' || e.type === 'metadata')
        const skipped = run?.skipped ?? run?.events.filter((e) => e.type === 'skipped').length ?? 0
        const tone: Tone = run?.error && !run.done ? 'error' : run?.done && skipped > 0 ? 'warn' : run?.done ? 'ok' : 'warn'
        const badge = !run ? 'Waiting'
          : run.error && !run.done ? 'Failed'
          : !run.done ? (last?.type === 'metadata' ? 'Writing the metadata…' : last?.type === 'copy' ? `Preparing ${last.index}/${last.total}` : 'Preparing…')
          : skipped > 0 ? `Prepared · ${plural(skipped, 'image', 'images')} skipped` : 'Prepared'
        const failed: FailedRow[] = [
          ...(run?.error && !run.done ? [{ key: 'error', label: 'Not prepared', message: run.error, error: true }] : []),
          ...(report ? Object.keys(report.checks).filter((c) => report.checks[c].failed > 0).map((c) => ({
            key: c, label: report.checks[c].label,
            message: report.entries.find((e) => e.check === c && e.status === 'failed')?.message ?? `${report.checks[c].failed} failed`,
            onView: report.checks[c].scope !== 'deployment' ? () => setViewing({ name, check: c }) : undefined,
          })) : run?.events.filter((e) => e.type === 'skipped').map((e, i) => ({ key: `skipped-${i}`, label: 'Skipped', message: e.type === 'skipped' ? `${e.name}: ${e.detail}` : '' })) ?? []),
        ]
        const open = opened === name
        return (
          <ResultRow key={name} name={name} images={run?.done ? run.processed ?? images : images} open={open} onToggle={() => setOpened(open ? null : name)}
                     subtitle={run?.done && did ? did : undefined} tone={tone} badge={badge}
                     failed={failed} passed={report ? passedRows(report) : []}
                     reportUrl={run?.reportId ? api.reportUrl(run.reportId, 'csv') : null} reportLabel="Download deployment report"
                     emptyText={run?.done ? 'Every image was prepared.' : run ? 'Being prepared…' : 'Not prepared yet.'} />
        )
      })}
    </ResultsTable>
  )
}
