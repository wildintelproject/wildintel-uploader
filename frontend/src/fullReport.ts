import { api } from './api'
import type { Report } from './types'

const cell = (value: unknown) => {
  const text = String(value ?? '')
  return /[",\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text
}

/** The reports of several folders — or deployments — as one CSV: a row for each image and check, as the report of each one has them, with a
 * first column saying whose it is. */
export function fullReportCsv(parts: { name: string; report: Report }[], whose: string): string {
  const rows = [[whose, 'identifier', 'check', 'status', 'message']]
  for (const { name, report } of parts) for (const e of report.entries) rows.push([name, e.identifier, e.check, e.status, e.message])
  return rows.map((r) => r.map(cell).join(',')).join('\r\n') + '\r\n'
}

/** Downloads the reports of these folders as one CSV. */
export async function downloadFullReport(parts: { name: string; reportId: string }[], whose: string, fileName: string): Promise<void> {
  const reports = await Promise.all(parts.map(async (p) => ({ name: p.name, report: await api.getReport(p.reportId) })))
  const url = URL.createObjectURL(new Blob([fullReportCsv(reports, whose)], { type: 'text/csv;charset=utf-8' }))
  const link = Object.assign(document.createElement('a'), { href: url, download: fileName })
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}
