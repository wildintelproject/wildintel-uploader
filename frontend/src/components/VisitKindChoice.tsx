import { useId, type ReactNode } from 'react'
import Notice from './Notice'
import { btnOutline, btnPrimary } from './PrepareFiles'

/** The choice made at a location whose installation can be ended in its own revision (#361): the next visit, or its definitive removal. */
export type VisitKind = 'next' | 'same'

interface Pending {
  /** The revision that is not finished, and the locations still to be visited in it. */
  previous: string
  missing: string[]
}

interface Props {
  location: string
  installedIn: string
  /** The revision of the next visit, and whether this visit is the one that starts it. */
  next: string
  starts: boolean
  lastVisit: string
  /** Null when neither is chosen: a past revision was picked. */
  value: VisitKind | null
  onChange: (kind: VisitKind) => void
  pending: Pending | null
  /** Why the locations could not be marked, if they could not. */
  error: string | null
  confirming: boolean
  marking: boolean
  onConfirming: (confirming: boolean) => void
  onMark: () => void
}

function Card({ title, badge, on, onPick, describedBy, children }: { title: string; badge?: string; on: boolean; onPick: () => void; describedBy?: string; children?: ReactNode }) {
  return (
    <div className={`rounded-xl border p-4 transition-colors ${on ? 'border-blue-500 bg-blue-50 dark:bg-blue-950/40' : 'border-zinc-300 dark:border-zinc-700 hover:border-zinc-400 dark:hover:border-zinc-500'}`}>
      <button type="button" role="radio" aria-checked={on} aria-label={title} aria-describedby={describedBy} onClick={onPick} className="flex w-full items-center gap-3 text-left">
        <span aria-hidden="true" className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full border-2 ${on ? 'border-blue-500' : 'border-zinc-400 dark:border-zinc-600'}`}>
          <span className={`h-2.5 w-2.5 rounded-full bg-blue-500 ${on ? 'scale-100' : 'scale-0'}`} />
        </span>
        <span className="min-w-0 flex-1 text-sm font-semibold text-zinc-900 dark:text-zinc-100">{title}</span>
        {badge && <span className="shrink-0 rounded-full border border-zinc-300 dark:border-zinc-600 px-2.5 py-0.5 text-xs text-zinc-500 dark:text-zinc-400">{badge}</span>}
      </button>
      {children && <div className="mt-2 pl-8">{children}</div>}
    </div>
  )
}

export default function VisitKindChoice({ location, installedIn, next, starts, lastVisit, value, onChange, pending, error, confirming, marking, onConfirming, onMark }: Props) {
  const heading = useId()
  const removal = useId()
  const one = pending?.missing.length === 1
  return (
    <div className="mt-4 space-y-3 rounded-xl border border-zinc-200 dark:border-zinc-700 p-4">
      <div>
        <h5 id={heading} className="text-base font-semibold">What kind of visit is this?</h5>
        <p className="text-sm text-zinc-500 dark:text-zinc-400">Last visited in {lastVisit}.</p>
      </div>
      <div role="radiogroup" aria-labelledby={heading} className="space-y-3">
        <Card title={starts ? `Start new revision ${next}` : `Visit in revision ${next}`} badge={starts ? 'New revision' : undefined} on={value === 'next'} onPick={() => onChange('next')}>
          {value === 'next' && pending && (
            <Notice kind="warning" role="alert" action={confirming ? (
              <span className="flex gap-2">
                <button type="button" className={btnOutline} disabled={marking} onClick={() => onConfirming(false)}>Cancel</button>
                <button type="button" className={btnPrimary} disabled={marking} onClick={onMark}>Yes, mark {one ? 'it' : 'them'} as not visited</button>
              </span>
            ) : (
              <button type="button" className={btnOutline} disabled={marking} onClick={() => onConfirming(true)}>Mark {one ? pending.missing[0] : `${pending.missing.length} locations`} as not visited &amp; continue →</button>
            )}>
              {confirming
                ? <>Once this is done, the visit book of <strong>{pending.previous}</strong> will be consolidated and it cannot be modified. Do you want to mark {pending.missing.join(', ')} as not visited?</>
                : <>{pending.previous} still has {pending.missing.length} pending location{one ? '' : 's'}: <strong>{pending.missing.join(', ')}</strong>. To start {next}, {one ? 'it' : 'they'} will have to be marked as not visited.</>}
            </Notice>
          )}
        </Card>
        <Card title={`Stay in revision ${installedIn} (remove the camera and archive)`} badge={`Keeps the visit in ${installedIn}`} on={value === 'same'} onPick={() => onChange('same')} describedBy={removal}>
          <p id={removal} className="text-sm text-zinc-500 dark:text-zinc-400">{location} was installed in {installedIn}. This visit removes the camera for good in the same trip and archives the location.</p>
        </Card>
      </div>
      {error && <Notice kind="error" role="alert">{error}</Notice>}
    </div>
  )
}
