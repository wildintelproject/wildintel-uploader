import type { VisitsCsvProgress } from './api'

/** How much of the whole check is done, from 0 to 100: reading the rows is the first half, checking the visits the second. */
export function visitsCsvPercent(p: VisitsCsvProgress): number {
  const part = p.total > 0 ? p.done / p.total : 1
  return Math.round((p.step === 'rows' ? part / 2 : 0.5 + part / 2) * 100)
}

/** What the check is doing, for the line over its bar. */
export function describeVisitsCsvProgress(p: VisitsCsvProgress | null): string {
  if (!p) return 'Checking the file…'
  const what = p.step === 'rows' ? 'Reading the rows' : 'Checking the visits'
  return `${what}… ${p.done.toLocaleString('en-US')} of ${p.total.toLocaleString('en-US')}`
}
