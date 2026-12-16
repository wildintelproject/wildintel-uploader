/**
 * #303 — a deployment that fails a Must pass check for a real reason can go on: the failure is accepted, for that deployment only, with a
 * reason that is kept in its comments. The check stays Must pass for the rest.
 */
import { useState } from 'react'
import { btnOutline } from './PrepareFiles'

const reasonClass = 'min-w-48 flex-1 px-3 py-2 text-sm rounded border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-1 focus:ring-blue-500'

/** A check that must pass and failed: which, what it is called and what it found. */
export interface Failure { check: string; label: string; message: string }

/** The reasons the failures were accepted with, by the folder of the deployment and by check. They are of one run of the checks: the next
 * one empties them, as it may find something else. */
export type Acceptances = Record<string, Record<string, string | undefined> | undefined>

export function isAccepted(accepted: Acceptances, folder: string, failure: Failure): boolean {
  return accepted[folder]?.[failure.check] !== undefined
}

/** A line written by withAccepted: all of its shape, so a line of the user's that only starts like one stays. */
const NOTE = /^Accepted although ".+" failed \(.+\): /

/** The comments without the notes of what was accepted: those are of the deployment they were written in, not of the next one there. */
export function withoutAccepted(comments: string | null | undefined): string | null {
  return comments?.split('\n').filter((line) => !NOTE.test(line)).join('\n').trim() || null
}

/** A deployment with what was accepted of it written in its comments, after what the user wrote; itself when nothing was. */
export function withAccepted<T extends { comments?: string | null }>(deployment: T, accepted: Acceptances, folder: string, failures: Failure[]): T {
  const lines = failures.filter((f) => isAccepted(accepted, folder, f))
    .map((f) => `Accepted although "${f.label}" failed (${f.message}): ${accepted[folder]![f.check]}`)
  return lines.length === 0 ? deployment : { ...deployment, comments: [deployment.comments?.trim(), ...lines].filter(Boolean).join('\n') }
}

function FailureRow({ deployment, failure, accepted, onAccept }: {
  deployment: string; failure: Failure; accepted: string | undefined; onAccept: (reason: string | undefined) => void
}) {
  const [reason, setReason] = useState('')
  const what = `${failure.label} of ${deployment}`
  return (
    <li className="rounded-lg border border-zinc-200 dark:border-zinc-700 p-3 space-y-2">
      <p className="text-sm"><span className="font-mono">{deployment}</span> · <strong>{failure.label}</strong> failed</p>
      {accepted !== undefined ? (
        <div className="flex flex-wrap items-center gap-2">
          <p className="mr-auto text-sm text-amber-800 dark:text-amber-300">Accepted: {accepted}</p>
          <button type="button" className={btnOutline} aria-label={`Undo: ${what}`} onClick={() => onAccept(undefined)}>Undo</button>
        </div>
      ) : (
        <div className="flex flex-wrap items-center gap-2">
          <input className={reasonClass} aria-label={`Why it is right: ${what}`} placeholder="Why it is right (kept with the deployment)"
                 value={reason} onChange={(e) => setReason(e.target.value)} />
          <button type="button" className={btnOutline} aria-label={`Accept with reason: ${what}`} disabled={!reason.trim()}
                  onClick={() => onAccept(reason.trim())}>Accept with reason</button>
        </div>
      )}
    </li>
  )
}

/** The Must pass checks that failed, one by one, to accept each with its reason. */
export default function AcceptFailedChecks({ deployments, accepted, onChange }: {
  deployments: { folder: string; id: string; failures: Failure[] }[]
  accepted: Acceptances
  onChange: (accepted: Acceptances) => void
}) {
  const failing = deployments.filter((d) => d.failures.length > 0)
  if (failing.length === 0) return null
  return (
    <section className="mt-4 space-y-2" aria-label="Accept failed checks">
      <h3 className="font-semibold">Failed checks that must pass</h3>
      <p className="text-sm text-zinc-500 dark:text-zinc-400">
        Fix them, or — when what a check found is right — accept it for that deployment, saying why. The reason is added to the comments of the deployment.
        Running the checks again asks for it again.
      </p>
      <ul className="space-y-2">
        {failing.flatMap((d) => d.failures.map((failure) => (
          <FailureRow key={`${d.folder}/${failure.check}`} deployment={d.id} failure={failure} accepted={accepted[d.folder]?.[failure.check]}
                      onAccept={(reason) => onChange({ ...accepted, [d.folder]: { ...accepted[d.folder], [failure.check]: reason } })} />
        )))}
      </ul>
    </section>
  )
}
