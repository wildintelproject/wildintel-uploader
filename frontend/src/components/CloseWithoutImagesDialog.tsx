import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import { NO_IMAGES_REASONS, noImagesLabel } from '../noImages'
import { btnOutline, btnPrimary, inputClass, labelClass } from '../pages/ImportDeploymentPage'
import type { NoImagesReason, StoredVisit } from '../types'

/** Closes the deployment a visit started with no images — and says why — or, for one already closed so, opens it again (#287). The deployment stays in the
 * records with its reason, is no longer offered to import, and is not uploaded. */
export default function CloseWithoutImagesDialog({ researchProjectId, visit, deployment, reopen = false, current, onDone, onCancel }: {
  researchProjectId: string
  /** The visit that left the camera. */
  visit: StoredVisit
  /** The deployment it started, as the dashboards call it: R0041-DONA_0043. */
  deployment: string
  /** Opens it again instead of closing it. */
  reopen?: boolean
  /** What it was closed with, when it is opened again. */
  current?: { reason: NoImagesReason; note?: string | null }
  onDone: (visit: StoredVisit) => void
  onCancel: () => void
}) {
  const [reason, setReason] = useState<NoImagesReason | ''>('')
  const [note, setNote] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const first = useRef<HTMLSelectElement | HTMLButtonElement>(null)
  useEffect(() => { first.current?.focus() }, [])
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape' && !saving) onCancel() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onCancel, saving])

  const title = reopen ? `Open ${deployment} again` : `Close ${deployment} with no images`
  const needsNote = reason === 'other' && note.trim() === ''
  async function submit() {
    if (saving || (!reopen && (reason === '' || needsNote))) return
    setSaving(true); setError(null)
    try {
      onDone(await api.closeWithoutImages(researchProjectId, visit, reopen ? null : (reason as NoImagesReason), note))
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not save it.')
      setSaving(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-black/50 p-4" role="presentation">
      <section role="dialog" aria-modal="true" aria-label={title} className="my-8 w-full max-w-lg rounded-2xl border border-zinc-200 dark:border-zinc-700 bg-white dark:bg-zinc-900 p-6 space-y-5">
        <div>
          <h3 className="text-lg font-semibold text-zinc-900 dark:text-zinc-100">{title}</h3>
          {reopen ? (
            <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-300">
              It was closed with no images ({current ? noImagesLabel(current.reason).toLowerCase() : 'no reason given'}{current?.note ? `: ${current.note}` : ''}). Opening it again offers it to import, and its two visits can be edited again.
            </p>
          ) : (
            <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-300">
              Use it when the images of this deployment are lost or will never exist: the card failed, the images were deleted, the camera only took junk. It stays in the records with its reason,
              is no longer offered to import and is not uploaded; its two visits cannot be edited while it is closed (a stolen camera is told by the visit that finds it).
            </p>
          )}
        </div>
        {!reopen && (
          <>
            <div>
              <label htmlFor="cwi-reason" className={labelClass}>Why are there no images?</label>
              <select id="cwi-reason" ref={first as React.RefObject<HTMLSelectElement>} className={inputClass} value={reason} onChange={(e) => setReason(e.target.value as NoImagesReason | '')}>
                <option value="">Choose a reason…</option>
                {NO_IMAGES_REASONS.map((r) => <option key={r.value} value={r.value}>{r.label}</option>)}
              </select>
              {reason !== '' && <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">{NO_IMAGES_REASONS.find((r) => r.value === reason)?.hint}</p>}
            </div>
            <div>
              <label htmlFor="cwi-note" className={labelClass}>Note {reason === 'other' ? '(required)' : '(optional)'}</label>
              <textarea id="cwi-note" className={inputClass} rows={3} maxLength={1000} value={note} onChange={(e) => setNote(e.target.value)} placeholder="For example: the card filled in two days and the images were deleted." />
            </div>
          </>
        )}
        {error && <p role="alert" className="text-sm text-red-600 dark:text-red-400">{error}</p>}
        <div className="flex justify-end gap-2">
          <button type="button" className={btnOutline} disabled={saving} onClick={onCancel}>Cancel</button>
          <button type="button" ref={reopen ? (first as React.RefObject<HTMLButtonElement>) : undefined} className={btnPrimary} disabled={saving || (!reopen && (reason === '' || needsNote))} onClick={() => void submit()}>
            {saving ? 'Saving…' : reopen ? 'Open it again' : 'Close with no images'}
          </button>
        </div>
      </section>
    </div>
  )
}
