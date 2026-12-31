import { captureMethodLabel, CAPTURE_METHOD_OPTIONS, asksCaptureMethod, withCaptureMethod, type CaptureMethod } from '../captureMethod'
import { withEvent } from '../importEvents'
import { inTheApp, listWorking } from '../researchProjects'
import AcceptFailedChecks, { isAccepted, withAccepted, withoutAccepted } from '../components/AcceptFailedChecks'
import type { Acceptances, Failure } from '../components/AcceptFailedChecks'
import { OpenCell, TABLE, TableCard } from '../components/DashboardParts'
import TimeLeftBar, { type BatchTiming } from '../components/TimeLeftBar'
import CheckResultsTable from '../components/CheckResultsTable'
import ValidationDashboard, { formatRun } from '../components/ValidationDashboard'
import WizardStep from '../components/WizardStep'
import { formatDay, formatLocal, formatVisitWhen } from '../dateFormat'
import TrapperAccountNotice, { trapperAccountReady } from '../components/TrapperAccountNotice'
import type { TrapperAccount } from '../components/TrapperAccountNotice'
import { Fragment, createContext, useContext, useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { api } from '../api'
import { describeImageCheckProgress } from '../imageCheckProgress'
import type { ImageCheckProgress } from '../api'
import { defaultResearchProject } from '../defaultResearchProject'
import RevisionSquares from '../components/RevisionSquares'
import ClosedVisitsTable, { closedVisitKey } from '../components/ClosedVisitsTable'
import LinkButton from '../components/LinkButton'
import SdCardsTable from '../components/SdCardsTable'
import { Glyph } from '../components/ViewSwitch'
import { ICON_PATHS } from '../components/IconButton'
import { DownloadIcon, RunAgainIcon } from '../components/ActionIcons'
import { MENU_ICONS, PageHeader } from '../components/TaskCard'
import { useDefaultResearchProject } from '../components/DefaultResearchProject'
import type { TrapperCredentials } from '../api'
import CheckboxList from '../components/CheckboxList'
import ChoiceCards from '../components/ChoiceCards'
import Combobox from '../components/Combobox'
import OptionCards from '../components/OptionCards'
import type { Option } from '../components/OptionCards'
import { EMPTY_DEPLOYMENT_FIELDS, EMPTY_RESEARCH_PROJECT } from '../types'
import type { ClosedVisit, ClosedVisitTarget, LogEntry, SdCard, StoredVisit } from '../types'
import { applyEntry, entryLabel, entryPeriod } from '../epicollectImport'
import RecordingPeriod from '../components/RecordingPeriod'
import PrefilledDetails from '../components/PrefilledDetails'
import TimeFixPage from './TimeFixPage'
import Notice, { BadgeIcon, Mark, mark, StatusIcon } from '../components/Notice'
import AvailableFixes, { FixesBadge, type Fix } from '../components/AvailableFixes'
import type { DateSource, Period } from '../components/DateSourcePicker'
import type { EpicollectEntry } from '../epicollectImport'
import { RESEARCH_PROJECT_LIMITS, shownProjectErrors, validateResearchProject } from '../researchProjectValidation'
import { isUtcZone, refusedDates, shownErrors, stampTimezone, validateDeployment } from '../deploymentValidation'
import type {
  Report, AppSettings, CameraGroup, CollectionPath, CheckLevel, PreprocessingOptions, PreprocessingSettings, ResizeSummary, SimilarityMethod, StatisticCheck, StatisticsParams, DeploymentCheck, DeploymentCheckResult, DeploymentFields,
  FeatureType, GuessedDetails, ImageCheck, ImportEvent, LocalLocation, LocalResearchProject, PreviousDeployment, ResearchProject, ScanResult,
  SessionSummary, UploadTarget, ValidationResult,
} from '../types'
import { PAGE_CLASS } from '../components/PageBar'
import { exifTagLabel } from '../exifTags'
import { APP_NAME } from '../appName'

export const inputClass = 'w-full px-3 py-2 text-sm rounded border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-800 text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-1 focus:ring-blue-500 font-mono'
export const labelClass = 'block text-sm font-semibold mb-1.5 text-zinc-700 dark:text-zinc-300'
export const hintClass = 'text-xs text-zinc-500 dark:text-zinc-400 mt-1'
export const btnPrimary = 'px-4 py-2 text-sm rounded bg-blue-600 text-white hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors'
export const btnOutline = 'px-4 py-2 text-sm border border-zinc-300 dark:border-zinc-600 text-zinc-700 dark:text-zinc-300 rounded hover:bg-zinc-100 dark:hover:bg-zinc-700 transition-colors disabled:opacity-50'

export function SmallSpinner() {
  return <div className="w-4 h-4 border border-zinc-500 border-t-zinc-200 rounded-full animate-spin" />
}

export function StepHeading({ children }: { children: ReactNode }) {
  return <h4 className="text-lg font-semibold mb-1 text-zinc-900 dark:text-zinc-100">{children}</h4>
}

type ConnStatus = 'idle' | 'testing' | 'ok' | 'error'

function fieldId(label: string) {
  return `field-${label.toLowerCase().replace(/[^a-z0-9]+/g, '-')}`
}

/** Whether the fields of the details say they are Camtrap DP's — on for a page that also asks for others (see MoreDetailsForm). */
export const CamtrapDpContext = createContext(false)

/** The tag of a field that is one of Camtrap DP's deployments table, when the page asks for it. */
export function CamtrapDpTag() {
  if (!useContext(CamtrapDpContext)) return null
  return (
    <span title="A field of the Camtrap Data Package deployments table"
          className="shrink-0 text-[10px] font-medium uppercase tracking-wide px-1.5 py-0.5 rounded bg-emerald-100 dark:bg-emerald-900/40 text-emerald-700 dark:text-emerald-300">Camtrap DP</span>
  )
}

export function FieldLabel({ id, label, required, inline = true }: { id: string; label: string; required?: boolean; inline?: boolean }) {
  const tag = required && <span className="text-[11px] uppercase tracking-wide text-red-600 dark:text-red-400">Required</span>
  // inline: "Required" follows the tag, as in the fields that have buttons beside them
  return (
    <div className={`flex items-baseline mb-1.5 ${inline ? 'gap-2' : 'justify-between'}`}>
      <span className="flex items-baseline gap-2">
        <label className="text-sm font-semibold text-zinc-700 dark:text-zinc-300" htmlFor={id}>{label}</label>
        <CamtrapDpTag />
      </span>
      {tag}
    </div>
  )
}

/** A single optional text/number field in the deployment details grid. */
export function Field({ label, value, onChange, type = 'text', min, max, step, hint, required, placeholder, error, list, maxLength, readOnly }: {
  label: string; value: string; onChange: (v: string) => void; type?: string; min?: number; max?: number; step?: number | string
  hint?: string; required?: boolean; placeholder?: string; error?: string; list?: string; maxLength?: number; readOnly?: boolean
}) {
  const id = fieldId(label)
  return (
    <div>
      <FieldLabel id={id} label={label} required={required} />
      <input id={id} className={`${inputClass} ${error ? 'border-red-500 dark:border-red-500' : ''} ${readOnly ? 'bg-zinc-100 dark:bg-zinc-900 cursor-default' : ''}`} type={type} min={min} max={max} step={step} value={value}
             placeholder={placeholder} list={list} maxLength={maxLength} readOnly={readOnly} aria-invalid={error ? true : undefined} onChange={(e) => onChange(e.target.value)} />
      {error && error !== 'Required' && <p className="text-xs text-red-600 dark:text-red-400 mt-1">{error}</p>}
      {hint && <p className={hintClass}>{hint}</p>}
    </div>
  )
}

/** Whether the cameras of a location ignore summer time: it has no default, it has to be chosen. */
export function DstSelect({ value, onChange, error }: { value: string; onChange: (v: string) => void; error?: string }) {
  const id = fieldId('Summer time')
  return (
    <div>
      <FieldLabel id={id} label="Summer time" required />
      <select id={id} className={`${inputClass} ${error ? 'border-red-500 dark:border-red-500' : ''}`} value={value} aria-invalid={error ? true : undefined} onChange={(e) => onChange(e.target.value)}>
        <option value="">Choose…</option>
        <option value="no">The cameras follow summer time</option>
        <option value="yes">The cameras ignore summer time</option>
      </select>
      {error && error !== 'Required' && <p className="text-xs text-red-600 dark:text-red-400 mt-1">{error}</p>}
    </div>
  )
}

/** A date-and-time field with the browser's own calendar picker. Values
 * travel as ISO local timestamps ("2024-09-04T13:10:00"), the format the
 * scan and the API already use. */
export function DateTimeField({ label, value, onChange, hint, required, error, extra }: {
  label: string; value: string; onChange: (v: string) => void; hint?: string; required?: boolean; error?: string
  /** Beside the input: shortcuts to fill it. */
  extra?: ReactNode
}) {
  const id = fieldId(label)
  const shown = value.slice(0, 19) // a timezone suffix would make the input reject it
  return (
    <div>
      <FieldLabel id={id} label={label} required={required} inline={!!extra} />
      <div className={extra ? 'flex items-center gap-2 flex-wrap' : undefined}>
        <input id={id} type="datetime-local" step={1} className={`${inputClass} [color-scheme:light] dark:[color-scheme:dark] ${extra ? '!w-72 max-w-full flex-none' : ''}`}
               aria-invalid={error ? true : undefined}
               value={shown} onChange={(e) => onChange(e.target.value.length === 16 ? `${e.target.value}:00` : e.target.value)} />
        {extra}
      </div>
      {error && <p className="text-xs text-red-600 dark:text-red-400 mt-1">{error}</p>}
      {value.length > 19 && <p className="text-xs font-mono text-zinc-500 dark:text-zinc-400 mt-1">Saved as {value}</p>}
      {hint && <p className={hintClass}>{hint}</p>}
    </div>
  )
}

/** A titled group of related fields. */
export function FormCard({ title, description, tag, children }: { title?: string; description?: string; tag?: ReactNode; children: ReactNode }) {
  return (
    <section className="mb-5 p-5 rounded-lg border border-zinc-200 dark:border-zinc-700 bg-zinc-50/60 dark:bg-zinc-800/40">
      {title && <h5 className="flex items-baseline gap-2 text-sm font-semibold text-zinc-900 dark:text-zinc-100">{title}{tag}</h5>}
      {description && <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-0.5">{description}</p>}
      <div className={title || description ? 'mt-4' : ''}>{children}</div>
    </section>
  )
}

/** A dropdown field restricted to a fixed set of options, with a blank
 * "not set" choice. */
export function SelectField({ label, value, onChange, options, hint, allowEmpty = true }: {
  label: string; value: string; onChange: (v: string) => void; options: { value: string; label: string }[]; hint?: string; allowEmpty?: boolean
}) {
  const id = fieldId(label)
  return (
    <div>
      <FieldLabel id={id} label={label} />
      <select id={id} className={inputClass} value={value} onChange={(e) => onChange(e.target.value)}>
        {allowEmpty && <option value="">—</option>}
        {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
      {hint && <p className={hintClass}>{hint}</p>}
    </div>
  )
}

/** A single yes/no field — unchecked means "not recorded", not "no". */
function CheckboxField({ label, checked, onChange, hint }: { label: string; checked: boolean; onChange: (v: boolean) => void; hint?: string }) {
  return (
    <div>
      <label className="flex items-center gap-2 text-sm text-zinc-700 dark:text-zinc-300 cursor-pointer">
        <input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} />
        {label}
      </label>
      {hint && <p className={`${hintClass} ml-6`}>{hint}</p>}
    </div>
  )
}

/** A yes/no field as a card with a switch — off means "not recorded", not "no". */
export function SwitchRow({ label, hint, checked, onChange, disabled = false, required = false, tone = 'blue', plain = false }: { label: string; hint: string; checked: boolean; onChange: (v: boolean) => void; disabled?: boolean; required?: boolean; tone?: 'blue' | 'green'
  /** Without a box of its own: a row of a card, with a line between it and the next. */
  plain?: boolean }) {
  return (
    <div className={`flex items-center gap-4 ${plain ? 'py-4' : 'rounded-xl border border-zinc-200 dark:border-zinc-700 bg-zinc-50/60 dark:bg-zinc-800/40 px-5 py-4'} ${disabled ? 'opacity-50' : ''}`}>
      <div className="flex-1 min-w-0">
        <p className="flex items-baseline gap-2 text-base font-semibold text-zinc-900 dark:text-zinc-100">{label}<CamtrapDpTag />{required && <span className="text-[11px] uppercase tracking-wide text-red-600 dark:text-red-400">Required</span>}</p>
        <p className={`${hintClass} mt-0.5`}>{hint}</p>
      </div>
      <button type="button" role="switch" aria-checked={checked} aria-label={label} disabled={disabled} onClick={() => onChange(!checked)}
              className={`relative w-11 h-6 shrink-0 rounded-full transition-colors ${checked ? (tone === 'green' ? 'bg-emerald-500' : 'bg-blue-600') : 'bg-zinc-300 dark:bg-zinc-600'}`}>
        <span className={`absolute top-0.5 left-0.5 w-5 h-5 rounded-full bg-white transition-transform ${checked ? 'translate-x-5' : ''}`} />
      </button>
    </div>
  )
}

/** Each field's description, as worded by Camtrap DP's own
 * deployments-table-schema.json. */
export const DESCRIPTIONS = {
  deploymentID: 'Unique identifier of the deployment.',
  locationID: 'Identifier of the deployment location.',
  locationName: 'Name given to the deployment location.',
  latitude: 'Latitude of the deployment location in decimal degrees, using the WGS84 datum.',
  longitude: 'Longitude of the deployment location in decimal degrees, using the WGS84 datum.',
  coordinateUncertainty: 'Horizontal distance from the given latitude and longitude describing the smallest circle containing the deployment location. Expressed in meters. Especially relevant when coordinates are rounded to protect sensitive species.',
  timezone: "IANA timezone the camera's clock was set to (e.g. Europe/Madrid). It gives both dates their timezone designator.",
  setupBy: 'Name or identifier of the trapper or organization that deployed the camera.',
  cameraID: 'The camera’s serial number.',
  cameraModel: 'Manufacturer and model, written as manufacturer-model.',
  cameraDelay: 'Predefined duration after detection when further activity is ignored.',
  cameraHeight: 'Height at which the camera was deployed. Expressed in meters. Not to be combined with camera depth.',
  cameraDepth: 'Depth at which the camera was deployed. Expressed in meters. Not to be combined with camera height.',
  cameraTilt: 'Angle at which the camera was deployed in the vertical plane. Expressed in degrees, with -90 facing down, 0 horizontal and 90 facing up.',
  cameraHeading: 'Angle at which the camera was deployed in the horizontal plane. Expressed in decimal degrees clockwise from north, with values ranging from 0 to 360: 0 = north, 90 = east, 180 = south, 270 = west.',
  detectionDistance: 'Maximum distance at which the camera can reliably detect activity.',
  timestampIssues: 'True if timestamps in the media resource for the deployment are known to have (unsolvable) issues (e.g. unknown timezone, am/pm switch).',
  baitUse: 'True if bait was used for the deployment. More information can be provided in tags or comments.',
  featureType: 'Type of the feature (if any) associated with the deployment.',
  habitat: 'Short characterization of the habitat at the deployment location.',
  deploymentGroups: 'Deployment group(s) associated with the deployment. Deployment groups can have a spatial (arrays, grids, clusters), temporal (sessions, seasons, months, years) or other context. Formatted as a pipe (|) separated list for multiple values, with values preferably formatted as key:value pairs.',
  deploymentTags: 'Tag(s) associated with the deployment. Formatted as a comma separated list for multiple values, with values optionally formatted as key:value pairs.',
  deploymentComments: 'Comments or notes about the deployment.',
} as const

/** A multi-line field. */
export function TextAreaField({ label, value, onChange, maxLength, error, hint, hideLabel = false }: {
  label: string; value: string; onChange: (v: string) => void; maxLength?: number; error?: string; hint?: string
  /** The label is only the name of the field for assistive technology: what it asks is said above it. */
  hideLabel?: boolean
}) {
  const id = fieldId(label)
  return (
    <div>
      {hideLabel ? <label className="sr-only" htmlFor={id}>{label}</label> : <FieldLabel id={id} label={label} />}
      <textarea id={id} rows={4} maxLength={maxLength} value={value} aria-invalid={error ? true : undefined}
                className={`${inputClass} ${error ? 'border-red-500 dark:border-red-500' : ''}`} onChange={(e) => onChange(e.target.value)} />
      {error && <p className="text-xs text-red-600 dark:text-red-400 mt-1">{error}</p>}
      {(hint || maxLength) && <p className={hintClass}>{hint}{hint && maxLength ? ' ' : ''}{maxLength ? `${value.length}/${maxLength}` : ''}</p>}
    </div>
  )
}

// The choices of Trapper's own "Add research project" form, keyed by its option numbers.
export const SAMPLING_DESIGN_OPTIONS = ['simpleRandom', 'systematicRandom', 'clusteredRandom', 'experimental', 'targeted', 'opportunistic']
  .map((label, i) => ({ value: String(i + 1), label }))
export const SENSOR_METHOD_OPTIONS = ['activityDetection', 'timeLapse', 'both'].map((label, i) => ({ value: String(i + 1), label }))
export const ANIMAL_TYPES_OPTIONS = ['unmarked', 'marked', 'both'].map((label, i) => ({ value: String(i + 1), label }))
export const BAIT_USE_OPTIONS = ['none', 'scent', 'food', 'visual', 'acoustic', 'other'].map((label, i) => ({ value: String(i + 1), label }))

/** One thing the preprocessing does — optional (a box to tick) or always done. */
export function PreprocessItem({ title, always, checked, onToggle, disabledReason, children }: {
  title: string; always?: boolean; checked?: boolean; onToggle?: () => void; disabledReason?: string; children: ReactNode
}) {
  return (
    <li className="p-4 rounded-lg border border-zinc-200 dark:border-zinc-700">
      <div className="flex items-center gap-2 mb-1">
        {always ? (
          <span className="text-xs uppercase tracking-wide px-1.5 py-0.5 rounded bg-zinc-200 dark:bg-zinc-700 text-zinc-600 dark:text-zinc-300">Always</span>
        ) : (
          <input type="checkbox" aria-label={title} checked={Boolean(checked) && !disabledReason} disabled={Boolean(disabledReason)} onChange={onToggle} />
        )}
        <h5 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">{title}</h5>
      </div>
      <div className="text-sm text-zinc-600 dark:text-zinc-400">{children}</div>
      {disabledReason && <p className="text-xs text-red-600 dark:text-red-400 mt-2">{disabledReason}</p>}
    </li>
  )
}

/** "renaming, resizing and adding metadata", for the import step's sentence. */
export function describePreprocessing(steps: Set<PreprocessStep>): string {
  const names = [steps.has('rename') && 'renaming', steps.has('resize') && 'resizing', steps.has('metadata') && 'adding metadata to'].filter(Boolean) as string[]
  if (names.length === 0) return 'as they are'
  return `${names.length > 1 ? `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]}` : names[0]} them`
}

/** The opt-in checks as a table: one row per check, with whether to run it
 * and whether it must pass to move past this step. "Required" is only
 * meaningful — and only enabled — alongside "run". */
/** How a check is: while the checks run, waiting for its turn, running or done; once they ran, passed or failed; none when it is skipped. */
export type CheckStatus = 'waiting' | 'running' | 'done' | 'passed' | 'failed' | 'none'

export function CheckTable<T extends string>({ options, enabled, required, status, describe, outcome, opened, onOpen, onToggleEnabled, onToggleRequired, onSetEnabled, onSetRequired }: {
  options: { value: T; label: string }[]; enabled: Set<T>; required: Set<T>
  /** A line under each check's name, saying what it looks for. */
  describe?: (value: T) => string | undefined
  /** How a check ended — how many images failed it (null for a check of the whole folder) — shown as a badge and a count. Left out, no such columns. */
  outcome?: (value: T) => { failed: number; images: number | null } | undefined
  /** The check whose failures are open, and what opening one does: a check that failed has a chevron. */
  opened?: T | null
  onOpen?: (value: T) => void
  /** How each check is going — shown in a first column: running, or how it ended. Left out, there is no column. */
  status?: (value: T) => CheckStatus
  onToggleEnabled: (value: T) => void; onToggleRequired: (value: T) => void
  /** The whole new set of checks to run / that must pass — what the "all" boxes in the header ask for. */
  onSetEnabled: (next: Set<T>) => void; onSetRequired: (next: Set<T>) => void
}) {
  const th = 'px-3 py-2 text-xs font-medium text-zinc-500 dark:text-zinc-400'
  const values = options.map((o) => o.value)
  const runValues = values.filter((v) => enabled.has(v))
  const allRun = runValues.length === values.length
  const someRun = runValues.length > 0
  // "Required" only means something for a check that runs, so the "all" box speaks for those.
  const allRequired = runValues.length > 0 && runValues.every((v) => required.has(v))
  const someRequired = runValues.some((v) => required.has(v))
  const without = (set: Set<T>) => new Set([...set].filter((v) => !values.includes(v)))
  const indeterminate = (partial: boolean) => (el: HTMLInputElement | null) => { if (el) el.indeterminate = partial }
  return (
    <table className="w-full text-sm mb-4 border border-zinc-200 dark:border-zinc-700 rounded">
      <thead className="bg-zinc-50 dark:bg-zinc-800/50">
        <tr>
          {status && <th scope="col" className={`${th} w-12 text-center`}><span className="sr-only">Status</span></th>}
          <th scope="col" className={`${th} text-left`}>{outcome ? 'Tests' : 'Check'}</th>
          <th scope="col" className={`${th} text-center`}>
            <span className="inline-flex items-center gap-2">
              <input type="checkbox" aria-label="Run all checks" checked={allRun} ref={indeterminate(someRun && !allRun)}
                     onChange={() => {
                       if (allRun) { onSetEnabled(without(enabled)); onSetRequired(without(required)) } else onSetEnabled(new Set([...enabled, ...values]))
                     }} />
              Run
            </span>
          </th>
          <th scope="col" className={`${th} text-center`}>
            <span className="inline-flex items-center gap-2">
              <input type="checkbox" aria-label="Require all checks" checked={allRequired} disabled={!someRun} ref={indeterminate(someRequired && !allRequired)}
                     onChange={() => onSetRequired(allRequired ? without(required) : new Set([...required, ...runValues]))} />
              Required to continue
            </span>
          </th>
          {outcome && <th scope="col" className={`${th} text-center`}>Status</th>}
          {outcome && <th scope="col" className={`${th} text-center`}>Failed images</th>}
          {outcome && <th scope="col" className={`${th} w-8`}><span className="sr-only">Open</span></th>}
        </tr>
      </thead>
      <tbody className="divide-y divide-zinc-200 dark:divide-zinc-700">
        {options.map((opt) => (
          <tr key={opt.value}>
            {status && <td className="px-3 py-2 text-center"><CheckStatusIcon status={status(opt.value)} required={required.has(opt.value)} label={opt.label} /></td>}
            <td className="px-3 py-2 text-zinc-700 dark:text-zinc-300">
              {opt.label}
              {describe?.(opt.value) && <span className="block text-xs text-zinc-500 dark:text-zinc-400">{describe(opt.value)}</span>}
            </td>
            <td className="px-3 py-2 text-center">
              <input type="checkbox" aria-label={opt.label} checked={enabled.has(opt.value)} onChange={() => onToggleEnabled(opt.value)} />
            </td>
            <td className="px-3 py-2 text-center">
              <input type="checkbox" aria-label="Required to continue" checked={required.has(opt.value)}
                     disabled={!enabled.has(opt.value)} onChange={() => onToggleRequired(opt.value)} />
            </td>
            {outcome && (() => {
              const result = outcome(opt.value)
              const failed = result !== undefined && result.failed > 0
              return (
                <>
                  <td className="px-3 py-2 text-center">
                    {result && <span className={`inline-block whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-semibold ${failed ? 'bg-amber-100 dark:bg-amber-900/40 text-amber-800 dark:text-amber-300' : 'bg-emerald-100 dark:bg-emerald-900/40 text-emerald-700 dark:text-emerald-300'}`}>
                      {failed ? '▲ Failed' : '▲ Passed'}</span>}
                  </td>
                  <td className="px-3 py-2 text-center">{result ? (result.images === null ? (failed ? '—' : 0) : result.failed) : ''}</td>
                  <td className="px-3 py-2 text-center">
                    {failed && onOpen && (
                      <button type="button" aria-label={`${opened === opt.value ? 'Close' : 'Open'} the failures of ${opt.label}`} aria-expanded={opened === opt.value}
                              className="text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-100" onClick={() => onOpen(opt.value)}>{opened === opt.value ? '⌄' : '›'}</button>
                    )}
                  </td>
                </>
              )
            })()}
          </tr>
        ))}
      </tbody>
    </table>
  )
}

/** How strict a check is: it is skipped, only warns about what it finds, or must pass for the step to go on. */
export type Strictness = 'skip' | 'warn' | 'must'

export const STRICTNESS_CHOICES: { value: Strictness; label: string }[] = [
  { value: 'skip', label: 'Skip' }, { value: 'warn', label: 'Warn' }, { value: 'must', label: 'Must pass' },
]


/** A step of the preparation of the images: always done, or one that can be switched off for this run (its `step`). */
export interface PreprocessRow { key: string; label: string; always?: boolean; step?: PreprocessStep; text: ReactNode; disabledReason?: string }

/** The steps the images go through as they are prepared, each with whether it is done — here and in an import of a revision. */
export function PreprocessStepsTable({ rows, active, onToggle, disabled = false }: {
  rows: PreprocessRow[]
  active: (row: PreprocessRow) => boolean
  onToggle: (step: PreprocessStep) => void
  /** While the images are being prepared: nothing can be switched. */
  disabled?: boolean
}) {
  return (
    <div className="mb-4"><TableCard label="Processing steps"><div className="overflow-x-auto">
      <table className={TABLE.table}>
        <thead className={TABLE.head}>
          <tr>
            <th scope="col" className={TABLE.th}>Step</th>
            <th scope="col" className={`${TABLE.th} !text-center w-28`}>Include</th>
          </tr>
        </thead>
        <tbody className={TABLE.body}>
          {rows.map((r) => (
            <tr key={r.key} className={TABLE.row(false)}>
              <td className={`${TABLE.cell} text-zinc-800 dark:text-zinc-200`}>
                <span className="font-semibold">{r.label}</span>
                <span className="block text-xs font-normal text-zinc-500 dark:text-zinc-400">{r.text}</span>
                {r.disabledReason && <span className="block text-xs font-normal text-red-600 dark:text-red-400">{r.disabledReason}</span>}
              </td>
              <td className={`${TABLE.cell} text-center`}>
                {r.always
                  ? <span className="rounded-full border border-zinc-300 dark:border-zinc-700 bg-zinc-100 dark:bg-zinc-800 px-2.5 py-0.5 text-xs font-semibold text-zinc-600 dark:text-zinc-300">Always</span>
                  : <input type="checkbox" className="h-4 w-4" aria-label={r.label} checked={active(r)} disabled={Boolean(r.disabledReason) || disabled} onChange={() => onToggle(r.step!)} />}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div></TableCard></div>
  )
}

/** What the step Add metadata writes into each image, from the settings — and which of its fields are not set there yet. */
export function WrittenMetadata({ settings, projectName, coverage, onOpenSettings }: {
  settings: PreprocessingSettings
  projectName: string
  /** Where the images were taken, when the settings do not say a coverage. */
  coverage: string
  onOpenSettings?: () => void
}) {
  const [open, setOpen] = useState(false)
  const missing = [!settings.owner && 'Owner', !settings.publisher && 'Publisher'].filter(Boolean) as string[]
  return (
    <div className="rounded-lg border border-zinc-200 dark:border-zinc-700 mb-4">
      <button type="button" aria-expanded={open} onClick={() => setOpen((o) => !o)} className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left">
        <span>
          <span className="block text-sm font-semibold text-zinc-900 dark:text-zinc-100">What gets written into each image</span>
          {missing.length > 0 && (
            <span className="block text-xs text-amber-600 dark:text-amber-400">
              {missing.length} {missing.length === 1 ? 'field isn’t' : 'fields aren’t'} set in Settings yet: {missing.join(' and ')}
            </span>
          )}
        </span>
        <svg aria-hidden="true" viewBox="0 0 24 24" className={`h-4 w-4 shrink-0 fill-none stroke-current text-zinc-500 transition-transform ${open ? 'rotate-180' : ''}`} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M6 9l6 6 6-6" /></svg>
      </button>
      {open && (
        <div className="px-4 pb-4">
          <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5 text-xs">
            <dt className="text-zinc-500 dark:text-zinc-400">Creator</dt>
            <dd className="font-mono">{`CT (<camera make and model> ${projectName || 'Unknown'})`}</dd>
            <dt className="text-zinc-500 dark:text-zinc-400">Owner</dt>
            <dd className="font-mono">{settings.owner || 'Unknown'}{!settings.owner && <span className="ml-2 text-amber-600 dark:text-amber-400 font-sans">not set in Settings</span>}</dd>
            <dt className="text-zinc-500 dark:text-zinc-400">Publisher</dt>
            <dd className="font-mono">{settings.publisher || 'Unknown'}{!settings.publisher && <span className="ml-2 text-amber-600 dark:text-amber-400 font-sans">not set in Settings</span>}</dd>
            <dt className="text-zinc-500 dark:text-zinc-400">Rights</dt>
            <dd className="font-mono">{`© ${settings.owner || 'Unknown'}, ${new Date().getFullYear()}. All rights reserved.`}</dd>
            <dt className="text-zinc-500 dark:text-zinc-400">License</dt>
            <dd className="font-mono break-all">{settings.license_url}</dd>
            <dt className="text-zinc-500 dark:text-zinc-400">Coverage</dt>
            <dd className="font-mono">{settings.coverage || coverage}</dd>
            <dt className="text-zinc-500 dark:text-zinc-400">Identifiers</dt>
            <dd>The hash of each original and of the image kept, so each can be traced back.</dd>
          </dl>
          {onOpenSettings && <button type="button" className={`${btnOutline} mt-3`} onClick={() => onOpenSettings()}>Open Settings</button>}
        </div>
      )}
    </div>
  )
}

/** The colour of each: blue for skipping — neutral, not a problem —, yellow for warning, red for what blocks. */
const STRICTNESS_ACTIVE: Record<Strictness, string> = {
  skip: 'bg-blue-600 text-white', warn: 'bg-yellow-500 text-yellow-950', must: 'bg-red-600 text-white',
}
export const STRICTNESS_SOFT: Record<Strictness, string> = {
  skip: 'bg-blue-100 dark:bg-blue-900/40 text-blue-800 dark:text-blue-300',
  warn: 'bg-yellow-100 dark:bg-yellow-900/40 text-yellow-800 dark:text-yellow-300',
  must: 'bg-red-100 dark:bg-red-900/40 text-red-800 dark:text-red-300',
}

export function strictnessOf(enabled: boolean, required: boolean): Strictness {
  return !enabled ? 'skip' : required ? 'must' : 'warn'
}

/** The checks as a table of one row each, with how strict each is (skip, warn, must pass) and how it ended — the failed ones open
 * the images that failed them. */
export function StrictnessTable<T extends string>({ options, enabled, required, running, states, results = false, unit, describe, outcome, opened, onOpen, note, detail, onChoose }: {
  options: { value: T; label: string }[]; enabled: Set<T>; required: Set<T>
  /** Whether the checks are being run now. */
  running: boolean
  /** While they run, how far each one is — the one running, the ones done —, when the server tells it: the others wait for their turn. */
  states?: Partial<Record<T, 'running' | 'done'>>
  /** The table of results: how strict each check was is only told, not chosen, and the checks are not editable. */
  results?: boolean
  /** What a failure counts, when it is not images — "deployment" for a session, whose checks are counted by the deployments that failed them. */
  unit?: { one: string; many: string }
  describe?: (value: T) => string | undefined
  /** How a check ended: the images that failed it (null for a check of the whole folder). Undefined while it has no result. */
  outcome: (value: T) => { failed: number; images: number | null } | undefined
  opened?: T | null
  onOpen?: (value: T) => void
  /** What to say under a check that failed — its row gets a line of its own. */
  note?: (value: T) => ReactNode
  /** What a failed check opens to, under its row: where it failed and why. */
  detail?: (value: T) => ReactNode
  onChoose?: (value: T, strictness: Strictness) => void
}) {
  const th = `${TABLE.th} sticky top-0 bg-zinc-100 dark:bg-zinc-900`
  return (
    <div className="mb-3"><TableCard label="Checks"><div className="max-h-[26rem] overflow-y-auto">
      <table className={TABLE.table}>
        <thead className={TABLE.head}>
          <tr>
            {results && onOpen && <th scope="col" className={`${th} w-10`}><span className="sr-only">Open</span></th>}
            {results && <th scope="col" className={`${th} w-12`}><span className="sr-only">Status</span></th>}
            <th scope="col" className={`${th} text-left`}>Check</th>
            <th scope="col" className={`${th} text-center`}>How strict</th>
            {results && <th scope="col" className={`${th} text-right`}>Result</th>}
          </tr>
        </thead>
        <tbody className={TABLE.body}>
          {options.map((opt) => {
            const runs = enabled.has(opt.value)
            const current = strictnessOf(runs, required.has(opt.value))
            const result = runs && !running ? outcome(opt.value) : undefined
            const failed = result !== undefined && result.failed > 0
            const status = runs && running && states ? (states[opt.value] ?? 'waiting') : checkStatus(runs, running, result ? !failed : null)
            return (
              <Fragment key={opt.value}>
              <tr className={`${TABLE.row(false)} ${failed && current === 'must' ? 'bg-red-50 dark:bg-red-950/30' : ''}`}>
                {results && onOpen && <OpenCell open={opened === opt.value} available={failed} onToggle={() => onOpen(opt.value)}
                                                label={`${opened === opt.value ? 'Close' : 'Open'} the failures of ${opt.label}`} />}
                {results && <td className="pl-4 py-3 text-center align-middle"><CheckStatusIcon status={status} required={current === 'must'} label={opt.label} /></td>}
                <td className="px-4 py-3 text-zinc-800 dark:text-zinc-200">
                  <span className="font-medium">{opt.label}</span>
                  {describe?.(opt.value) && <span className="block text-xs text-zinc-500 dark:text-zinc-400">{describe(opt.value)}.</span>}
                </td>
                <td className="px-4 py-3 text-center">
                  {results ? (
                    <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${STRICTNESS_SOFT[current]}`}>{STRICTNESS_CHOICES.find((c) => c.value === current)!.label}</span>
                  ) : (
                  <div role="radiogroup" aria-label={`How strict: ${opt.label}`} className="inline-flex rounded-md border border-zinc-300 dark:border-zinc-600 overflow-hidden">
                    {STRICTNESS_CHOICES.map((c) => (
                      <button key={c.value} type="button" role="radio" aria-checked={current === c.value}
                              className={`px-3 py-1.5 text-xs font-medium leading-tight transition-colors ${
                                current === c.value ? STRICTNESS_ACTIVE[c.value] : 'text-zinc-600 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-700'
                              }`}
                              onClick={() => onChoose?.(opt.value, c.value)}>{c.label}</button>
                    ))}
                  </div>
                  )}
                </td>
                {results && <td className="px-4 py-3 text-right">
                  {!runs ? <span className="text-xs text-zinc-400 dark:text-zinc-500">Skipped</span> : result && (
                    <span className="inline-flex flex-col items-end gap-0.5">
                      <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${!failed ? 'bg-emerald-100 dark:bg-emerald-900/40 text-emerald-700 dark:text-emerald-300' : current === 'must' ? 'bg-red-600 text-white' : 'bg-amber-100 dark:bg-amber-900/40 text-amber-800 dark:text-amber-300'}`}>
                        {!failed ? 'Passed' : current === 'must' ? 'Failed · must pass' : 'Failed'}
                      </span>
                      {failed && <span className="text-xs text-zinc-500 dark:text-zinc-400">{unit ? `${result.failed.toLocaleString('en-US')} ${result.failed === 1 ? unit.one : unit.many}` : result.images === null ? 'Whole folder' : `${result.failed.toLocaleString('en-US')} ${result.failed === 1 ? 'image' : 'images'}`}</span>}
                    </span>
                  )}
                </td>}
              </tr>
              {failed && note?.(opt.value) && (
                <tr>{results && onOpen && <td />}{results && <td />}<td colSpan={3} className="px-4 pb-3 -mt-1 text-xs text-zinc-600 dark:text-zinc-400">{note(opt.value)}</td></tr>
              )}
              {failed && detail && opened === opt.value && (
                <tr><td colSpan={results ? (onOpen ? 5 : 4) : 2} className="bg-zinc-200/70 dark:bg-black px-6 py-5 sm:pl-16">{detail(opt.value)}</td></tr>
              )}
              </Fragment>
            )
          })}
        </tbody>
      </table>
    </div></TableCard></div>
  )
}

/** Whether a check is running, or how it ended: passed, or failed — which stops you if it is required to continue. */
/** How far the checks are while they run, as the preprocessing says it: "Check 2 of 6", how much of them is done, and what the one running is doing. */
export function ChecksProgress({ checks, states, detail }: { checks: string[]; states: Partial<Record<string, 'running' | 'done'>>; detail?: string }) {
  const total = checks.length
  const done = checks.filter((c) => states[c] === 'done').length
  const current = Math.max(1, Math.min(total, done + (checks.some((c) => states[c] === 'running') ? 1 : 0)))
  const share = total ? (done / total) * 100 : 0
  return (
    <div className="mb-4" role="status" aria-label={`Check ${current} of ${total}`}>
      <div className="flex items-baseline justify-between text-sm">
        <span className="font-semibold text-zinc-900 dark:text-zinc-100">Check {current} of {total}</span>
        <span className="text-zinc-500 dark:text-zinc-400">{Math.round(share)}%</span>
      </div>
      <div className="mt-2 h-2 rounded-full bg-zinc-200 dark:bg-zinc-700 overflow-hidden">
        <div className="h-full rounded-full bg-blue-600 transition-all" style={{ width: `${share}%` }} />
      </div>
      {detail && <p className="mt-1.5 text-sm text-zinc-500 dark:text-zinc-400">{detail}</p>}
    </div>
  )
}

export function CheckStatusIcon({ status, required, label }: { status: CheckStatus; required: boolean; label: string }) {
  if (status === 'running') return <span role="status" aria-label={`${label}: running`} title="Running…" className="inline-flex"><SmallSpinner /></span>
  if (status === 'waiting') return <span role="img" aria-label={`${label}: waiting`} title="Waiting for its turn" className="inline-block h-4 w-4 rounded-full border-2 border-zinc-300 dark:border-zinc-600" />
  if (status === 'done') return <span role="img" aria-label={`${label}: done`} title="Done — its result comes when every check has run" className="inline-flex text-zinc-400 dark:text-zinc-500"><StatusIcon kind="success" className="h-5 w-5" /></span>
  if (status === 'passed') return <span role="img" aria-label={`${label}: passed`} title="Passed" className="inline-flex text-emerald-500"><StatusIcon kind="success" className="h-5 w-5" /></span>
  if (status === 'failed') {
    return required
      ? <span role="img" aria-label={`${label}: failed`} title="Failed — it is required to continue" className="inline-flex text-red-500"><StatusIcon kind="error" className="h-5 w-5" /></span>
      : <span role="img" aria-label={`${label}: failed`} title="Failed" className="inline-flex text-amber-500"><StatusIcon kind="warning" className="h-5 w-5" /></span>
  }
  return <span aria-hidden="true" className="text-zinc-400 dark:text-zinc-600">–</span>
}

export function toggled<T>(set: Set<T>, value: T): Set<T> {
  const next = new Set(set)
  if (next.has(value)) next.delete(value); else next.add(value)
  return next
}

/** What's wrong with a typed number that must lie in a range ('' is only "missing" when required). */
export function rangeError(text: string, min: number, max: number, required: boolean): string | undefined {
  if (text.trim() === '') return required ? 'Required' : undefined
  const n = Number(text)
  return Number.isFinite(n) && n >= min && n <= max ? undefined : `Must be between ${min} and ${max}.`
}

export type OriginSource = 'trapper' | 'manual'

// A new location's form, its numbers as typed.
/** What the visit that left the camera tells of the deployment: the camera, who set it up, and the details of the site — what the visit does not say stays as it was. */
export function fillFromVisit(d: DeploymentFields, start: StoredVisit): DeploymentFields {
  return {
    ...d,
    camera_id: start.camera_id ?? d.camera_id, camera_model: start.camera_model ?? d.camera_model,
    setup_by: start.setup_by ?? start.trappers ?? d.setup_by,
    camera_interval: start.camera_interval ?? d.camera_interval, camera_height: start.camera_height ?? d.camera_height, camera_depth: start.camera_depth ?? d.camera_depth,
    camera_tilt: start.camera_tilt ?? d.camera_tilt, camera_heading: start.camera_heading ?? d.camera_heading, detection_distance: start.detection_distance ?? d.detection_distance,
    timestamp_issues: start.timestamp_issues ?? d.timestamp_issues, bait_use: start.bait_use ?? d.bait_use,
    capture_method: start.capture_method ?? d.capture_method,
    feature_type: start.feature_type ?? d.feature_type, habitat: start.habitat ?? d.habitat, deployment_groups: start.deployment_groups ?? d.deployment_groups,
    tags: start.tags?.length ? start.tags : d.tags,
  }
}

/** The revision (the collection) a closed visit gives its deployment: the session of the visit that collected the card, minus one — R0013 collects the
 * deployments of R0012, as the field records name them — and, when the sessions are not numbers, the session of the visit that left the camera. */
export function revisionOfVisit(c: ClosedVisit): number | null {
  // the collection the server names it (#263: a revision not visited between the two visits does not change it); one put together here has none
  const named = c.collection ? Number(/\d+/.exec(c.collection)?.[0]) : NaN
  if (named >= 1) return named
  const left = Number(/\d+/.exec(c.visit.session)?.[0]), collected = Number(/\d+/.exec(c.end.session)?.[0])
  const revision = collected >= 2 ? collected - 1 : left
  return revision >= 1 ? revision : null
}

/** The details of the deployment a closed visit gave, as what both its visits say mixes — the same mix the FieldworkLog gets, worked out by the server (`details`);
 * the visit that left the camera alone when there is none. What the visits do not say stays as it was. */
export function fillFromClosedVisit(d: DeploymentFields, c: ClosedVisit): DeploymentFields {
  if (!c.details) return fillFromVisit(d, c.visit)
  const said = Object.fromEntries(Object.entries(c.details).filter(([, v]) => v !== null && v !== undefined && v !== '' && !(Array.isArray(v) && v.length === 0)))
  return { ...d, ...said }
}

/** A closed visit as an option: when it was, where, which session, what was done there, and when its card was collected — and how many photos it had. */
/** The period of a deployment as ISO 8601, each end with the offset from UTC it was stamped with (2026-10-19T08:30:00+02:00) — the timezone is in them. An end with no offset says the timezone of the location after it. */
export const isoStamp = (v: string, timezone: string) => (/(Z|[+-]\d\d:\d\d)$/.test(v) || !timezone ? v : `${v} ${timezone}`)
export const isoPeriod = (start: string | null | undefined, end: string | null | undefined, timezone: string) =>
  start ? `${isoStamp(start, timezone)} → ${end ? isoStamp(end, timezone) : '…'}` : '—'
export const visitKey = closedVisitKey
export const visitLabel = (c: ClosedVisit) =>
  `${formatVisitWhen(c.visit)} · ${c.visit.location_id} · ${c.visit.session} · ${c.visit.actions.join(' + ')}${c.visit.sd ? ` · card ${c.visit.sd}` : ''} · collected on ${formatVisitWhen(c.end)}${c.end.num_photos != null ? ` (${c.end.num_photos} images)` : ''}`

export const EMPTY_LOCATION_DRAFT = { location_id: '', name: '', timezone: 'UTC', ignore_dst: 'no', latitude: '', longitude: '', coordinate_uncertainty: '' }

export const ORIGIN_SOURCE_OPTIONS: Option<OriginSource>[] = [
  { value: 'trapper', emoji: '🪤', title: 'From TRAPPER', description: 'Connect to TRAPPER and pick one — its fields fill in the form.', available: true },
  { value: 'manual', emoji: '✍️', title: 'By hand', description: 'Fill in the form yourself.', available: true },
]

/** The postvalidation checks that must pass by default: photos outside the dates of the deployment are an error, not a warning — the user can set it to Warn. */
export const DEFAULT_REQUIRED_DEPLOYMENT_CHECKS: DeploymentCheck[] = ['time_range', 'sd_card']

export const IMAGE_CHECK_OPTIONS: { value: ImageCheck; label: string }[] = [
  { value: 'corrupted', label: 'Corrupted images' },
  { value: 'sequence', label: 'Shooting order vs. filename sequence' },
  { value: 'structure', label: 'Folder structure (subfolders)' },
  { value: 'camera', label: 'Same camera on every image' },
  { value: 'exif', label: 'Required image data' },
  { value: 'duplicates', label: 'Duplicate images (same content)' },
]

export const IMAGE_CHECK_DESCRIPTIONS: Record<ImageCheck, string> = {
  corrupted: 'Checks that every image opens and decodes completely',
  sequence: 'Checks that the shooting order matches the order of the file names',
  structure: 'Checks that there are no subfolders other than the camera’s own (DCIM, 100MEDIA…)',
  camera: 'Checks that every image was taken by the same camera (model and id)',
  exif: 'Checks that every image has its capture date, camera model and camera id',
  duplicates: 'Checks for images with exactly the same content',
}

// In the order they run in (see DEPLOYMENT_CHECK_ORDER of the server), as IMAGE_CHECK_OPTIONS: the table of the checks follows them while they run.
export const DEPLOYMENT_CHECK_OPTIONS: { value: DeploymentCheck; label: string }[] = [
  { value: 'deployment_id', label: 'Deployment id format (R0033-DONA_01)' },
  { value: 'collection_prefix', label: 'Deployment id starts with its collection' },
  { value: 'collection_name', label: 'Collection name (R0033)' },
  { value: 'location', label: "Deployment id's location is the one chosen" },
  { value: 'time_range', label: 'Image dates fit the deployment (first at the start, last at the end)' },
  { value: 'camera', label: 'Camera consistency' },
  { value: 'sd_card', label: 'The SD card is the one the visit left' },
  { value: 'photo_count', label: 'The images are those the visit counted' },
  { value: 'image_count', label: 'Number of images is like the previous revisions' },
  { value: 'sequence_count', label: 'Number of sequences is like the previous revisions' },
  { value: 'sequence_length', label: 'Length of the sequences is like the previous revisions' },
]

/** How the postvalidation names each check, and what it says it does. */
export const DEPLOYMENT_CHECK_DISPLAY: Record<DeploymentCheck, { label: string; description: (locationId: string) => string }> = {
  deployment_id: { label: 'Deployment id format', description: () => 'It follows the pattern R + revision number + location, like R0033-DONA_01.' },
  collection_prefix: { label: 'Deployment id starts with its collection', description: () => 'The id begins with the collection you chose.' },
  collection_name: { label: 'Collection name', description: () => 'The collection name is written correctly.' },
  location: { label: "Deployment id's location is the one you chose", description: (id) => `The location in the id matches ${id}.` },
  time_range: { label: 'Image dates fit the deployment', description: () => 'No image before the start or after the card was collected, and the first one at the start. A camera that stopped earlier is only said.' },
  camera: { label: 'Camera consistency', description: () => 'Every image comes from one camera, the one the deployment says.' },
  image_count: { label: 'Number of images is like the previous revisions', description: () => 'The number of images is close to that of the previous revisions.' },
  sequence_count: { label: 'Number of sequences is like the previous revisions', description: () => 'The number of sequences is close to that of the previous revisions.' },
  sequence_length: { label: 'Length of the sequences is like the previous revisions', description: () => 'The length of the sequences is close to that of the previous revisions.' },
  sd_card: { label: 'The SD card is the one the visit left', description: () => 'The card you said the images come from is the one the visit left in the camera.' },
  photo_count: { label: 'The images are those the visit counted', description: () => 'The folder has the number of images the visit counted on the card when it collected it.' },
}

export const STATISTIC_CHECKS: StatisticCheck[] = ['image_count', 'sequence_count', 'sequence_length']

export const SIMILARITY_METHODS: { value: SimilarityMethod; label: string }[] = [
  { value: 'median', label: 'The median of the previous revisions' },
  { value: 'mean', label: 'The mean of the previous revisions' },
  { value: 'last', label: 'The last previous revision' },
  { value: 'range', label: 'The range the previous revisions span' },
]

export const ALL_DEPLOYMENT_CHECKS: DeploymentCheck[] = DEPLOYMENT_CHECK_OPTIONS.map((o) => o.value)

export const RANGE_RULE_LABELS = {
  first: 'the first image should be at the start: a photo is taken right after the camera is set up',
  before_start: 'it is before the start of the deployment',
  after_end: 'it is after the card was collected',
  last: 'the last image should be at the end',
  between: 'it should be within the deployment',
} as const

/** What the note of a camera that stopped before its card was collected says: when, how long before, and why when the visit says it. */
export function stoppedEarlyText(s: NonNullable<DeploymentCheckResult['stopped_early']>): string {
  const why = s.reason === 'card_full' ? ': the visit says the card was full' : s.reason === 'no_batteries' ? ': the visit says the batteries were flat' : ''
  const days = s.days >= 1 ? `${Math.round(s.days)} day${Math.round(s.days) === 1 ? '' : 's'}` : `${Math.round(s.days * 24)} hours`
  return `The camera stopped on ${formatLocal(s.date)}, ${days} before the card was collected${why}. That is not a problem of the dates.`
}

/** The postvalidation's own leeway, in hours, around the deployment's start and end. */
export const DEFAULT_TOLERANCE_HOURS = 1

/** Every check shown, as before anything is configured (or when the settings can't be read). */
export type WizardSettings = Pick<AppSettings, 'VALIDATION' | 'POSTVALIDATION' | 'PREPROCESSING'>

/** How each check starts in an import when the settings do not say it — as they started before it could be set: the dates of the images and the SD card have to
 * pass, the rest warn. The settings (VALIDATION.defaults, POSTVALIDATION.defaults) say it, and each import can still change it. */
export const IMAGE_CHECK_DEFAULTS: Record<ImageCheck, CheckLevel> = { corrupted: 'warn', sequence: 'warn', structure: 'warn', camera: 'warn', exif: 'warn', duplicates: 'warn' }
export const DEPLOYMENT_CHECK_DEFAULTS: Record<DeploymentCheck, CheckLevel> = {
  deployment_id: 'warn', collection_prefix: 'warn', collection_name: 'warn', location: 'warn', time_range: 'required', camera: 'warn',
  image_count: 'warn', sequence_count: 'warn', sequence_length: 'warn', sd_card: 'required', photo_count: 'warn',
}

/** The checks an import starts with, ticked and required, as the settings say how each starts: required and warn are ticked, skip is not, and required has to pass. */
export function startingChecks(settings: WizardSettings): { image: Set<ImageCheck>; requiredImage: Set<ImageCheck>; deployment: Set<DeploymentCheck>; requiredDeployment: Set<DeploymentCheck> } {
  const image = { ...IMAGE_CHECK_DEFAULTS, ...(settings.VALIDATION.defaults ?? {}) }
  const deployment = { ...DEPLOYMENT_CHECK_DEFAULTS, ...(settings.POSTVALIDATION.defaults ?? {}) }
  const pick = <K extends string>(levels: Record<K, CheckLevel>, keep: (l: CheckLevel) => boolean) => new Set((Object.keys(levels) as K[]).filter((k) => keep(levels[k])))
  return {
    image: pick(image, (l) => l !== 'skip'), requiredImage: pick(image, (l) => l === 'required'),
    deployment: pick(deployment, (l) => l !== 'skip'), requiredDeployment: pick(deployment, (l) => l === 'required'),
  }
}

export const DEFAULT_CHECK_SETTINGS: WizardSettings = {
  VALIDATION: { corrupted: true, sequence: true, structure: true, camera: true, exif: true, duplicates: true, defaults: IMAGE_CHECK_DEFAULTS, exif_fields: ['Model'], camera_levels: [['SerialNumber'], ['Make', 'Model'], ['Model']] },
  POSTVALIDATION: {
    defaults: DEPLOYMENT_CHECK_DEFAULTS,
    deployment_id: true, collection_prefix: true, collection_name: true, location: true, time_range: true, camera: true,
    image_count: true, sequence_count: true, sequence_length: true, sd_card: true, photo_count: true, tolerance_hours: DEFAULT_TOLERANCE_HOURS,
    sequence_gap_seconds: 60, min_revisions: 2, similarity_method: 'median',
    image_count_tolerance: 50, sequence_count_tolerance: 50, sequence_length_tolerance: 50,
  },
  PREPROCESSING: {
    rename: true, resize: true, resize_width: 2400, metadata: true, owner: '', publisher: '', coverage: '',
    license_url: 'https://creativecommons.org/licenses/by-nc/4.0/', ignore_dst: true, convert_to_utc: true,
  },
}

export type PreprocessStep = 'rename' | 'resize' | 'metadata'

const sizeText = (bytes: number) => (bytes >= 1e9 ? `${(bytes / 1e9).toFixed(1)} GB` : `${(bytes / 1e6).toFixed(1)} MB`)
/** What resizing did, in one line: "1,620 of 1,620 resized: 6000×4000 → 2400×1600, 14.1 GB → 2.3 GB". */
export function resizeSummaryText(s: ResizeSummary): string {
  const sizes = s.resized > 0 && s.before && s.after && s.before !== s.after ? `${s.before} → ${s.after}, ` : ''
  return `${s.resized.toLocaleString('en-US')} of ${s.images.toLocaleString('en-US')} resized: ${sizes}${sizeText(s.before_bytes)} → ${sizeText(s.after_bytes)}`
}

/** The statistical parameters as typed (strings), from the settings. */
export function statParamsOf(post: AppSettings['POSTVALIDATION']) {
  return {
    gap: String(post.sequence_gap_seconds), minRevisions: String(post.min_revisions), method: post.similarity_method,
    imageTol: String(post.image_count_tolerance), seqCountTol: String(post.sequence_count_tolerance), seqLenTol: String(post.sequence_length_tolerance),
  }
}

/** The numbers the typed statistical parameters mean, or null where one isn't valid. */
export function statParamsValid(p: ReturnType<typeof statParamsOf>): StatisticsParams | null {
  const number = (text: string) => (text.trim() !== '' && Number.isFinite(Number(text)) ? Number(text) : NaN)
  const gap = number(p.gap), minRevisions = number(p.minRevisions)
  const tolerances = [p.imageTol, p.seqCountTol, p.seqLenTol].map(number)
  if (!(gap > 0 && gap <= 86400) || !Number.isInteger(minRevisions) || minRevisions < 1 || minRevisions > 50) return null
  if (tolerances.some((t) => !(t >= 0 && t <= 1000))) return null
  return {
    sequence_gap_seconds: gap, min_revisions: minRevisions, method: p.method,
    image_count_tolerance: tolerances[0], sequence_count_tolerance: tolerances[1], sequence_length_tolerance: tolerances[2],
  }
}

// Camtrap DP's own "featureType" enum — deployments-table-schema.json.
export const FEATURE_TYPE_OPTIONS: { value: FeatureType; label: string }[] = [
  { value: 'roadPaved', label: 'Road (paved)' },
  { value: 'roadDirt', label: 'Road (dirt)' },
  { value: 'trailHiking', label: 'Trail (hiking)' },
  { value: 'trailGame', label: 'Trail (game)' },
  { value: 'roadUnderpass', label: 'Road underpass' },
  { value: 'roadOverpass', label: 'Road overpass' },
  { value: 'roadBridge', label: 'Road bridge' },
  { value: 'culvert', label: 'Culvert' },
  { value: 'burrow', label: 'Burrow' },
  { value: 'nestSite', label: 'Nest site' },
  { value: 'carcass', label: 'Carcass' },
  { value: 'waterSource', label: 'Water source' },
  { value: 'fruitingTree', label: 'Fruiting tree' },
]

// ── Step model ───────────────────────────────────────────────────────────────
// The wizard's screens, in order: the folder of images and what can be checked of
// it without knowing the deployment (one screen, in three steps), where it was taken, the deployment's own
// details, what can be checked once they are known, the list of what is done to
// the images, and the import into the local collections folder.

type StepKey = 'origin' | 'images' | 'dates' | 'checks' | 'prepare'

interface StepDescriptor { key: StepKey; label: string }

const STEPS: StepDescriptor[] = [
  { key: 'origin', label: 'Origin' },
  { key: 'images', label: 'Images' },
  { key: 'dates', label: 'Dates and details' },
  { key: 'checks', label: 'Check details' },
  { key: 'prepare', label: 'Prepare and save' },
]

/** The naming wildintel-tools expects: R + the revision as four digits, a
 * hyphen and the location id — "R0003-DONA_01". Empty until both are known. */
export function revisionOf(deploymentId: string): string {
  const match = /^R(\d{4})-/.exec(deploymentId)
  return match ? String(Number(match[1])) : ''
}

export function buildDeploymentId(revision: string, locationId: string | null | undefined): string {
  const n = Number(revision)
  if (!revision.trim() || !Number.isInteger(n) || n < 1 || n > 9999 || !locationId?.trim()) return ''
  return `R${String(n).padStart(4, '0')}-${locationId.trim()}`
}


/** "Reconyx HC600 · id P800HG08", whichever of the two is known. */
export function describeCamera(camera: CameraGroup): string {
  if (camera.values && Object.keys(camera.values).length > 0) return Object.entries(camera.values).map(([field, value]) => `${field} ${value}`).join(' · ')
  return [camera.model ?? 'unknown model', camera.camera_id ? `id ${camera.camera_id}` : 'no id'].join(' · ')
}

/** One check over several deployments: failed if it failed in any, passed if it passed in all, unknown otherwise. */
export function allPassed(results: (boolean | null)[]): boolean | null {
  if (results.some((r) => r === false)) return false
  return results.length > 0 && results.every((r) => r === true) ? true : null
}

/** The status a check shows: running while its step runs, then how it ended — or nothing, if it didn't run. */
export function checkStatus(runs: boolean, running: boolean, passed: boolean | null): CheckStatus {
  if (!runs) return 'none'
  if (running) return 'running'
  return passed === null ? 'none' : passed ? 'passed' : 'failed'
}

export function imageCheckPassed(check: ImageCheck, result: ValidationResult | null): boolean | null {
  if (!result) return null
  if (check === 'corrupted') return result.corrupted !== undefined ? result.corrupted.length === 0 : null
  if (check === 'sequence') return result.sequence_issues !== undefined ? result.sequence_issues.length === 0 : null
  if (check === 'exif') return result.exif_missing !== undefined ? Object.values(result.exif_missing).every((m) => m.count === 0) : null
  if (check === 'duplicates') return result.duplicates !== undefined ? result.duplicates.length === 0 && (result.duplicates_in_project ?? []).length === 0 : null
  if (check === 'camera') return result.cameras !== undefined ? result.cameras.length === 1 && (result.cameras_without_info ?? 0) === 0 : null
  return result.subdirectories !== undefined ? result.subdirectories.length === 0 : null
}

export function deploymentCheckPassed(check: DeploymentCheck, result: DeploymentCheckResult | null): boolean | null {
  if (!result) return null
  if (check === 'time_range') return result.out_of_range !== undefined ? result.out_of_range.length === 0 : null
  if (check !== 'camera') return result[check] !== undefined ? result[check]!.ok : null  // the naming and the statistical checks all say {ok}
  if (result.camera_mismatches === undefined) return null
  return result.camera_mismatches.length === 0 && (result.camera_models_found?.length ?? 0) <= 1
}

/** The checks that must pass and failed, each with what it found — what can be accepted with a reason (#303). */
export function failedChecks(required: DeploymentCheck[], result: DeploymentCheckResult | null): Failure[] {
  return required.filter((c) => deploymentCheckPassed(c, result) === false).map((check) => {
    const message = check === 'time_range' ? `${result!.out_of_range!.length} image(s) outside the deployment's dates`
      : check === 'camera' ? `${result!.camera_mismatches!.length} image(s) from another camera, ${result!.camera_models_found?.length ?? 0} camera model(s) found`
      : result![check]!.message
    return { check, label: DEPLOYMENT_CHECK_DISPLAY[check].label, message }
  })
}

/** Where the deployment was taken, and the timezone and summer-time setting it is read in, as tags. They are the location's — kept with it,
 * never asked for a deployment: every deployment there is read in them, and Trapper only accepts a package that declares the same ones. */
export function LocationTimeNote({ locationId, latitude, longitude, timezone, ignoreDst }: {
  locationId: string | null | undefined; latitude?: number | null; longitude?: number | null; timezone: string; ignoreDst: boolean
}) {
  if (!locationId) return null
  if (!timezone) {
    return <span className="block text-red-600 dark:text-red-400">The location <strong>{locationId}</strong> has no timezone, and a deployment needs it: add it to the location.</span>
  }
  const tag = 'rounded-full border border-zinc-300 dark:border-zinc-700 px-2.5 py-0.5 text-xs text-zinc-700 dark:text-zinc-300'
  return (
    <span className="flex flex-wrap gap-1.5">
      {latitude != null && longitude != null && <span className={tag}>GPS {latitude}, {longitude}</span>}
      <span className={tag}>{timezone}</span>
      <span className={tag}>{ignoreDst ? 'Ignores summer time' : 'Follows summer time'}</span>
    </span>
  )
}

/** The deployment's period, and — behind a tick — its camera, site and notes: Camtrap DP's own fields. */
type DetailsSection = 'camera' | 'site' | 'notes'

/** Line icons (24×24, stroke — lucide's shapes, as the settings page's), in the colour of the text. */
export const DETAILS_SECTIONS: { id: DetailsSection; label: string; icon: ReactNode }[] = [
  { id: 'camera', label: 'Camera', icon: <><path d="M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.5-3z" /><circle cx="12" cy="13" r="3" /></> },
  { id: 'site', label: 'Site', icon: <><path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0Z" /><circle cx="12" cy="10" r="3" /></> },
  { id: 'notes', label: 'Grouping and notes', icon: <><path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z" /><polyline points="14 2 14 8 20 8" /><line x1="16" x2="8" y1="13" y2="13" /><line x1="16" x2="8" y1="17" y2="17" /><line x1="10" x2="8" y1="9" y2="9" /></> },
]


/** A list of short values — typed in and added one by one, shown as chips that can be taken out again. */
function ChipEditor({ label, values, onChange, addLabel, placeholder, hint, suggestions, heading, empty }: {
  label: string; values: string[]; onChange: (values: string[]) => void; addLabel: string; placeholder: string; hint?: string; suggestions?: string[]
  /** What the field asks, as a heading above it — the label is then only its name for assistive technology. */
  heading?: string
  /** What is said while there is nothing in the list. */
  empty?: string
}) {
  const [text, setText] = useState('')
  const add = (value: string) => {
    const v = value.trim()
    if (v && !values.includes(v)) onChange([...values, v])
    setText('')
  }
  const id = fieldId(label)
  return (
    <div>
      {heading && <p className="text-lg font-semibold text-zinc-900 dark:text-zinc-100 mb-1">{heading}</p>}
      <div className={`flex items-baseline gap-2 ${heading ? 'sr-only' : 'mb-1.5'}`}>
        <label className="text-sm font-semibold text-zinc-700 dark:text-zinc-300" htmlFor={id}>{label}</label>
        <CamtrapDpTag />
      </div>
      {hint && <p className={`${hintClass} mb-2 mt-0`}>{hint}</p>}
      <div className="flex gap-2">
        <input id={id} className={`${inputClass} flex-1`} placeholder={placeholder} value={text} onChange={(e) => setText(e.target.value)}
               onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); add(text) } }} />
        <button type="button" aria-label={addLabel} className={btnOutline} disabled={!text.trim()} onClick={() => add(text)}>Add</button>
      </div>
      {values.length === 0 && empty && <p className={`${hintClass} mt-3`}>{empty}</p>}
      {values.length > 0 && (
        <div className="flex flex-wrap gap-2 mt-2">
          {values.map((v) => (
            <span key={v} className="inline-flex items-center gap-1.5 rounded-full border border-zinc-300 dark:border-zinc-600 px-3 py-1 text-xs font-mono text-zinc-700 dark:text-zinc-300">
              {v}
              <button type="button" aria-label={`Remove ${v}`} className="text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-100" onClick={() => onChange(values.filter((x) => x !== v))}>×</button>
            </span>
          ))}
        </div>
      )}
      {suggestions && suggestions.filter((x) => !values.includes(x)).length > 0 && (
        <div className="flex flex-wrap items-center gap-2 mt-2 text-xs text-zinc-500 dark:text-zinc-400">
          <span>Suggestions:</span>
          {suggestions.filter((x) => !values.includes(x)).map((x) => (
            <button key={x} type="button" className="rounded-full border border-dashed border-zinc-300 dark:border-zinc-600 px-2.5 py-0.5 font-mono hover:bg-zinc-100 dark:hover:bg-zinc-800" onClick={() => add(x)}>{x}</button>
          ))}
        </div>
      )}
    </div>
  )
}

/** A card of the details, with its title in capitals and its icon in a colour, and a line under them: what is inside is the card's own. */
function DetailCard({ title, icon, tone, children }: { title: string; icon: ReactNode; tone: string; children: ReactNode }) {
  return (
    <section className="rounded-2xl border border-zinc-200 dark:border-zinc-700 bg-zinc-50/60 dark:bg-zinc-800/30 p-5">
      <h6 className="flex items-center gap-2 border-b border-zinc-200 dark:border-zinc-700 pb-3 mb-4 text-sm font-bold uppercase tracking-wide text-zinc-800 dark:text-zinc-100">
        <svg aria-hidden="true" viewBox="0 0 24 24" className={`h-5 w-5 fill-none ${tone}`} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">{icon}</svg>
        {title}
      </h6>
      {children}
    </section>
  )
}

/** A section of the details — shut until it is opened, with how much of it is filled in on its header: "3 of 7". */
/** True while the details are shown as they were taken from a source, not to be edited: the fields of every card in it are disabled. */
export const LockedDetailsContext = createContext(false)
/** Where the details of the sections of the card come from — said in their line, with the lock. */
export const DetailsFromContext = createContext<string | null>(null)

export function SectionCard({ title, icon, filled, total, summary, optional = false, missing = 0, children }: { title: string; icon: ReactNode; filled: number; total: number; summary?: string; optional?: boolean; missing?: number; children: ReactNode }) {
  const [open, setOpen] = useState(false)
  const locked = useContext(LockedDetailsContext)
  const from = useContext(DetailsFromContext)
  return (
    <section className="rounded-lg border border-zinc-200 dark:border-zinc-700 mb-3" aria-label={title}>
      <button type="button" aria-expanded={open} onClick={() => setOpen((o) => !o)} className="flex w-full items-center gap-2 px-4 py-3 text-left">
        <svg aria-hidden="true" viewBox="0 0 24 24" className={`h-4 w-4 shrink-0 fill-none stroke-current transition-transform ${open ? 'text-blue-600 dark:text-blue-400' : '-rotate-90 text-zinc-400'}`} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M6 9l6 6 6-6" /></svg>
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" className="shrink-0 text-blue-600 dark:text-blue-400">{icon}</svg>
        <span className="min-w-0">
          <span className="block text-base font-semibold text-zinc-900 dark:text-zinc-100">{title}{optional && <span className="ml-2 text-xs font-normal text-zinc-500 dark:text-zinc-400">optional</span>}</span>
          {!open && (summary || (locked && from)) && <span className="block truncate text-sm text-zinc-500 dark:text-zinc-400">{[summary, locked && from && `From ${from}`].filter(Boolean).join(' · ')}</span>}
        </span>
        {locked && <svg role="img" aria-label="Locked" viewBox="0 0 24 24" className="ml-auto h-4 w-4 shrink-0 fill-none stroke-zinc-500 dark:stroke-zinc-400" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><rect x="5" y="11" width="14" height="9" rx="2" /><path d="M8 11V8a4 4 0 118 0v3" /></svg>}
        <span className={`${locked ? '' : 'ml-auto '}shrink-0 rounded-full px-2.5 py-0.5 text-xs font-medium ${missing > 0 ? 'bg-amber-100 dark:bg-amber-900/40 text-amber-800 dark:text-amber-300' : filled > 0 ? 'bg-emerald-100 dark:bg-emerald-900/40 text-emerald-700 dark:text-emerald-300' : 'bg-zinc-100 dark:bg-zinc-800 text-zinc-600 dark:text-zinc-300'}`}>{filled} of {total} filled{missing > 0 && ` · ${missing} required missing`}</span>
      </button>
      {/* a line between the header and what is under it, while it is open */}
      {open && <div className="border-t border-zinc-200 dark:border-zinc-700 px-4 pt-4 pb-4"><fieldset disabled={locked} className="contents">{children}</fieldset></div>}
    </section>
  )
}

const HEADINGS: { label: string; degrees: number }[] = [
  { label: 'N', degrees: 0 }, { label: 'NE', degrees: 45 }, { label: 'E', degrees: 90 }, { label: 'SE', degrees: 135 },
  { label: 'S', degrees: 180 }, { label: 'SW', degrees: 225 }, { label: 'W', degrees: 270 }, { label: 'NW', degrees: 315 },
]
export const roundPill = (active: boolean) => `px-4 py-2 text-sm font-medium rounded-full border transition-colors ${active ? 'bg-blue-600 border-blue-600 text-white' : 'border-zinc-300 dark:border-zinc-600 text-zinc-700 dark:text-zinc-300 hover:bg-zinc-100 dark:hover:bg-zinc-800'}`

/** An angle in degrees: its label, a short input with the degree sign, the quick picks beside it, and one line on what it means. */
function AngleRow({ label, value, onChange, min, max, placeholder, hint, error, required, children, unit = '°', step = 1 }: {
  label: string; value: number | null | undefined; onChange: (v: number | null) => void; min: number; max: number; placeholder: string
  hint: string; error?: string; required?: boolean; children: ReactNode
  /** What it is measured in, said at the end of the box (none: nothing is said). */
  unit?: string; step?: number | 'any'
}) {
  const id = fieldId(label)
  return (
    <div>
      <div className="flex items-baseline gap-2 mb-1.5">
        <label className="text-sm font-semibold text-zinc-700 dark:text-zinc-300" htmlFor={id}>{label}</label>
        <CamtrapDpTag />
        {required && <span className="text-[11px] uppercase tracking-wide text-red-600 dark:text-red-400">Required</span>}
      </div>
      {/* the box is as long as the column, and the quick values go under it */}
      <div className="relative">
        <input id={id} type="number" min={min} max={max} step={step} placeholder={placeholder} aria-invalid={error ? true : undefined}
               className={`${inputClass} ${unit ? 'pr-8' : ''} ${error ? 'border-red-500 dark:border-red-500' : ''}`}
               value={value?.toString() ?? ''} onChange={(e) => onChange(e.target.value ? Number(e.target.value) : null)} />
        {unit && <span aria-hidden="true" className="absolute right-3 top-1/2 -translate-y-1/2 text-sm text-zinc-500 dark:text-zinc-400 pointer-events-none">{unit}</span>}
      </div>
      <div className="mt-2 flex flex-wrap items-center gap-2">{children}</div>
      {error && <p className="text-xs text-red-600 dark:text-red-400 mt-1">{error}</p>}
      <p className={hintClass}>{hint}</p>
    </div>
  )
}

/** The heights a camera is usually put up at, in metres. */
const HEIGHTS = [0.5, 1, 1.5, 2]
/** The depths a camera is usually put at below the surface, in metres. */
const DEPTHS = [0.5, 1, 2, 5]
const TILTS: { label: string; degrees: number }[] = [{ label: 'Down −90°', degrees: -90 }, { label: 'Level 0°', degrees: 0 }, { label: 'Up 90°', degrees: 90 }]

/** The optional details of a deployment — its camera, its site, its groups, tags and comments — as three cards, every field in view. */
export function MoreDetailsForm({ deployment, errors, onField, cameraExtra, cameraNotice, cameraPicker, beforeMounted, hideSetup = false, afterCamera, camtrapTags = false, requiredKeys = [], cameraMissing = 0, hideSetupBy = false, askCaptureMethod = false }: {
  deployment: DeploymentFields; errors: ReturnType<typeof shownErrors>
  onField: <K extends keyof DeploymentFields>(key: K, value: DeploymentFields[K]) => void
  /** More fields for the Camera card, of the page that uses the form: how many there are, how many are filled in, and the fields themselves. */
  cameraExtra?: { total: number; filled: number; /** Whether there is something to ask under "How is it doing?" */ show?: boolean; /** What is asked above them — "How is it doing?" when the page says nothing */ title?: string; children: ReactNode }
  /** What the page tells first of the camera of the Camera card — which camera was there, say. */
  cameraNotice?: ReactNode
  /** More of the page's own, after the camera and before how it was mounted — the calibration, say. */
  beforeMounted?: ReactNode
  /** Not the set-up of the camera — how it is mounted, where it points, how it detects —: the visit takes it away, and puts none up. */
  hideSetup?: boolean
  /** What stands in the Camera card for the camera model and the camera id: a page that keeps its cameras asks for one of them instead. */
  cameraPicker?: ReactNode
  /** A card of the page that comes right after the Camera card. */
  afterCamera?: ReactNode
  /** Tags each field of the form as one of Camtrap DP's — for a page that asks for fields that are not, beside them. */
  camtrapTags?: boolean
  /** The fields (of the deployment) the page asks for: marked as required, and bait is then answered with its switch, off being "no". */
  requiredKeys?: string[]
  /** How many required fields the page asks for in the Camera card that are still empty, besides the ones of the deployment — the camera the page picks. */
  cameraMissing?: number
  /** A page that already asks who went — its visits — does not ask who set the camera up again. */
  hideSetupBy?: boolean
  /** The research project uses both capture methods: which one this camera has is chosen (#310). */
  askCaptureMethod?: boolean
}) {
  const ask = (key: string) => requiredKeys.includes(key)
  const [mount, setMount] = useState<'above' | 'below'>(deployment.camera_depth != null ? 'below' : 'above')
  const groups = (deployment.deployment_groups ?? '').split('|').map((g) => g.trim()).filter(Boolean)
  const count = (values: unknown[]) => values.filter((v) => v != null && v !== '' && v !== false).length
  // the required fields of a card that are still empty — the card says so instead of only how many are filled; a depth stands for a height
  const emptyIn = (keys: string[]) => requiredKeys.filter((k) => keys.includes(k)
    && ((deployment as unknown as Record<string, unknown>)[k === 'camera_height' && mount === 'below' ? 'camera_depth' : k] ?? '') === '').length
  const chooseMount = (next: 'above' | 'below') => {
    setMount(next)
    if (next === 'above') onField('camera_depth', null); else onField('camera_height', null)
  }
  const segment = (active: boolean) => `px-5 py-2 text-sm font-semibold rounded-lg transition-colors ${active ? 'bg-indigo-600 text-white shadow' : 'text-zinc-500 dark:text-zinc-400 hover:text-zinc-800 dark:hover:text-zinc-100'}`
  const [camera, site, notes] = DETAILS_SECTIONS
  const sum = (parts: (string | false | null | undefined)[]) => parts.filter(Boolean).join(' · ')
  const cameraSummary = sum([
    deployment.camera_model, deployment.camera_id,
    mount === 'above' ? deployment.camera_height != null && `${deployment.camera_height} m above the ground` : deployment.camera_depth != null && `${deployment.camera_depth} m below the surface`,
    deployment.camera_tilt != null && `tilt ${deployment.camera_tilt}°`, deployment.camera_heading != null && `heading ${deployment.camera_heading}°`,
    deployment.camera_interval != null && `delay ${deployment.camera_interval} s`, deployment.detection_distance != null && `detects up to ${deployment.detection_distance} m`,
    askCaptureMethod && !hideSetup && captureMethodLabel(deployment.capture_method ?? 'activityDetection'),
  ])
  const siteSummary = sum([
    FEATURE_TYPE_OPTIONS.find((o) => o.value === deployment.feature_type)?.label, deployment.habitat, deployment.setup_by && `set up by ${deployment.setup_by}`,
    deployment.bait_use && 'bait used', deployment.timestamp_issues && 'image dates may be wrong',
  ])
  const notesSummary = sum([groups.length > 0 && groups.join(', '), deployment.tags.length > 0 && `${deployment.tags.length} ${deployment.tags.length === 1 ? 'tag' : 'tags'}`, deployment.comments && 'comments'])
  return (
    <CamtrapDpContext.Provider value={camtrapTags}>
    <div>
      <SectionCard title="Camera" icon={camera.icon} total={7 + (askCaptureMethod && !hideSetup ? 1 : 0) + (cameraExtra?.total ?? 0)} summary={cameraSummary}
                   missing={emptyIn(['camera_model', 'camera_id', 'camera_height', 'camera_tilt', 'camera_heading', 'camera_interval', 'detection_distance']) + cameraMissing}
                   filled={count([deployment.camera_model, deployment.camera_id, mount === 'above' ? deployment.camera_height : deployment.camera_depth, deployment.camera_tilt, deployment.camera_heading, deployment.camera_interval, deployment.detection_distance]) + (askCaptureMethod && !hideSetup ? 1 : 0) + (cameraExtra?.filled ?? 0)}>
        {cameraNotice && <CamtrapDpContext.Provider value={false}>{cameraNotice}</CamtrapDpContext.Provider>}
        {/* what was there, then how the camera is — its state —, then the camera itself: the state is not of the one put up, but of the one that was there */}
        {cameraExtra && cameraExtra.show !== false && (
          <>
            <p className="text-sm font-semibold text-zinc-800 dark:text-zinc-200 mt-5 mb-2">{cameraExtra.title ?? 'How is it doing?'}</p>
            {/* what the page puts here is its own, not Camtrap DP's */}
            <CamtrapDpContext.Provider value={false}>{cameraExtra.children}</CamtrapDpContext.Provider>
          </>
        )}

        {cameraPicker ?? (
          <div className="grid grid-cols-2 gap-4">
            <Field label="Camera model" placeholder="e.g. Reconyx-PC800" hint={DESCRIPTIONS.cameraModel}
                   value={deployment.camera_model ?? ''} onChange={(v) => onField('camera_model', v || null)} />
            <Field label="Camera id" placeholder="e.g. P800HG08192031" hint={DESCRIPTIONS.cameraID}
                   value={deployment.camera_id ?? ''} onChange={(v) => onField('camera_id', v || null)} />
          </div>
        )}

        {askCaptureMethod && !hideSetup && (
          <div className="mt-4">
            <CamtrapDpContext.Provider value={false}>
              <SelectField label="Capture method" hint="What triggers this camera: this research project uses both." allowEmpty={false} options={CAPTURE_METHOD_OPTIONS}
                           value={deployment.capture_method ?? 'activityDetection'} onChange={(v) => onField('capture_method', v as CaptureMethod)} />
            </CamtrapDpContext.Provider>
          </div>
        )}

        {beforeMounted && <div className="mt-5"><CamtrapDpContext.Provider value={false}>{beforeMounted}</CamtrapDpContext.Provider></div>}

        {!hideSetup && (<>
        <section aria-label="Mounting and placement" className="mt-6 rounded-2xl border border-zinc-200 dark:border-zinc-700 bg-zinc-50/60 dark:bg-zinc-800/30 p-5">
        <h6 className="flex items-center gap-2 border-b border-zinc-200 dark:border-zinc-700 pb-3 mb-4 text-sm font-bold uppercase tracking-wide text-zinc-800 dark:text-zinc-100">
          <svg aria-hidden="true" viewBox="0 0 24 24" className="h-5 w-5 fill-none stroke-indigo-400" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M6 3h4v18H6zM10 6H8M10 10H8M10 14H8M10 18H8" /></svg>
          Mounting &amp; placement
        </h6>
        <p className="text-sm font-semibold text-zinc-800 dark:text-zinc-200 mb-1">How was it mounted?</p>
        <p className={`${hintClass} mt-0 mb-2`}>A camera is either above the ground or below the surface (snow, ice, water) — so there is one measurement.</p>
        <div className="mb-4 inline-flex gap-1 rounded-xl border border-zinc-200 dark:border-zinc-700 bg-zinc-100 dark:bg-zinc-900/60 p-1" role="group" aria-label="How was it mounted?">
          <button type="button" aria-pressed={mount === 'above'} className={segment(mount === 'above')} onClick={() => chooseMount('above')}>Above the ground</button>
          <button type="button" aria-pressed={mount === 'below'} className={segment(mount === 'below')} onClick={() => chooseMount('below')}>Below the surface</button>
        </div>
        <div>
          {mount === 'above' ? (
            <AngleRow label="Height above the ground (m)" placeholder="e.g. 1.2" min={0} max={1000} step="any" unit="m" value={deployment.camera_height} error={errors.camera_height} required={ask('camera_height')}
                      hint="Measured from the ground to the camera, in meters." onChange={(v) => onField('camera_height', v)}>
              {HEIGHTS.map((h) => <button key={h} type="button" aria-label={`Height ${h} m`} className={roundPill(deployment.camera_height === h)} onClick={() => onField('camera_height', h)}>{h} m</button>)}
            </AngleRow>
          ) : (
            <AngleRow label="Depth below the surface (m)" placeholder="e.g. 4.8" min={0} max={1000} step="any" unit="m" value={deployment.camera_depth} error={errors.camera_depth ?? errors.camera_height} required={ask('camera_height')}
                      hint="For underwater cameras, measured down from the surface, in meters." onChange={(v) => onField('camera_depth', v)}>
              {DEPTHS.map((d) => <button key={d} type="button" aria-label={`Depth ${d} m`} className={roundPill(deployment.camera_depth === d)} onClick={() => onField('camera_depth', d)}>{d} m</button>)}
            </AngleRow>
          )}
        </div>

        </section>

        <section aria-label="Where does it point?" className="mt-6 rounded-2xl border border-zinc-200 dark:border-zinc-700 bg-zinc-50/60 dark:bg-zinc-800/30 p-5">
          <h6 className="flex items-center gap-2 border-b border-zinc-200 dark:border-zinc-700 pb-3 mb-4 text-sm font-bold uppercase tracking-wide text-zinc-800 dark:text-zinc-100">
            <svg aria-hidden="true" viewBox="0 0 24 24" className="h-5 w-5 fill-none stroke-emerald-400" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="9" /><path d="M15.5 8.5l-2 5-5 2 2-5z" /></svg>
            Where does it point?
          </h6>
        <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
          <AngleRow label="Tilt" placeholder="e.g. -90" min={-90} max={90} value={deployment.camera_tilt} error={errors.camera_tilt} required={ask('camera_tilt')}
                    hint="Angle up or down: -90° faces the ground, 0° is level, 90° faces the sky." onChange={(v) => onField('camera_tilt', v)}>
            {TILTS.map((t) => <button key={t.label} type="button" className={roundPill(deployment.camera_tilt === t.degrees)} onClick={() => onField('camera_tilt', t.degrees)}>{t.label}</button>)}
          </AngleRow>
          <AngleRow label="Heading" placeholder="e.g. 225" min={0} max={360} value={deployment.camera_heading} error={errors.camera_heading} required={ask('camera_heading')}
                    hint="Compass direction, from 0° to 360°: 0 is north, 90 east, 180 south, 270 west." onChange={(v) => onField('camera_heading', v)}>
            {HEADINGS.map((h) => <button key={h.label} type="button" aria-label={`Heading ${h.label}`} className={roundPill(deployment.camera_heading === h.degrees)} onClick={() => onField('camera_heading', h.degrees)}>{h.label}</button>)}
          </AngleRow>
        </div>

        </section>

        <section aria-label="How does it detect?" className="mt-6 rounded-2xl border border-zinc-200 dark:border-zinc-700 bg-zinc-50/60 dark:bg-zinc-800/30 p-5">
          <h6 className="flex items-center gap-2 border-b border-zinc-200 dark:border-zinc-700 pb-3 mb-4 text-sm font-bold uppercase tracking-wide text-zinc-800 dark:text-zinc-100">
            <svg aria-hidden="true" viewBox="0 0 24 24" className="h-5 w-5 fill-none stroke-cyan-400" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M4 7h10M18 7h2M4 12h4M12 12h8M4 17h12M20 17h0" /><circle cx="16" cy="7" r="2" /><circle cx="10" cy="12" r="2" /><circle cx="18" cy="17" r="2" /></svg>
            How does it detect?
          </h6>
        <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
          <Field label="Camera delay (s)" type="number" min={0} step={1} placeholder="e.g. 120" hint={DESCRIPTIONS.cameraDelay} error={errors.camera_interval} required={ask('camera_interval')}
                 value={deployment.camera_interval?.toString() ?? ''} onChange={(v) => onField('camera_interval', v ? Number(v) : null)} />
          <Field label="Detection distance (m)" type="number" min={0} step="any" placeholder="e.g. 9.5" hint={DESCRIPTIONS.detectionDistance} error={errors.detection_distance}
                 value={deployment.detection_distance?.toString() ?? ''} onChange={(v) => onField('detection_distance', v ? Number(v) : null)} />
        </div>
        </section>
        </>)}
      </SectionCard>

      {/* what the page puts here is its own, not Camtrap DP's */}
      {afterCamera && <CamtrapDpContext.Provider value={false}>{afterCamera}</CamtrapDpContext.Provider>}

      <SectionCard title="Site" icon={site.icon} total={hideSetupBy ? 4 : 5} summary={siteSummary} missing={emptyIn(['feature_type', 'habitat', ...(hideSetupBy ? [] : ['setup_by']), 'bait_use', 'timestamp_issues'])} filled={count([deployment.feature_type, deployment.habitat, ...(hideSetupBy ? [] : [deployment.setup_by]), deployment.bait_use, deployment.timestamp_issues])}>
        <div className="space-y-5">
          <DetailCard title="What is in view?" tone="stroke-violet-400" icon={<><path d="M2 12s3.600-7 10-7 10 7 10 7-3.600 7-10 7S2 12 2 12z" /><circle cx="12" cy="12" r="3" /></>}>
            <p className="flex items-baseline gap-2 text-lg font-semibold text-zinc-900 dark:text-zinc-100 mb-1">What is the camera aimed at?<CamtrapDpTag /></p>
            <p className={`${hintClass} mt-0 mb-4`}>The kind of feature in view, if any.</p>
            <div className="flex flex-wrap gap-3" role="group" aria-label="Feature type">
              {FEATURE_TYPE_OPTIONS.map((o) => (
                <button key={o.value} type="button" aria-pressed={deployment.feature_type === o.value} className={`${roundPill(deployment.feature_type === o.value)} font-mono`}
                        onClick={() => onField('feature_type', deployment.feature_type === o.value ? null : o.value)}>{o.label}</button>
              ))}
            </div>
          </DetailCard>
          <DetailCard title="Habitat &amp; deployment" tone="stroke-emerald-400" icon={<><path d="M11 20A7 7 0 0 1 9.800 6.100C15.500 5 17 4.500 19 2c1 2 2 4.200 2 8 0 5.500-4.800 10-10 10z" /><path d="M2 21c0-3 1.850-5.360 5.080-6C9.500 14.520 12 13 13 12" /></>}>
            <div className="grid grid-cols-2 gap-4">
              <Field label="Habitat" placeholder="e.g. Mediterranean scrub" hint={DESCRIPTIONS.habitat}
                     value={deployment.habitat ?? ''} onChange={(v) => onField('habitat', v || null)} />
              {!hideSetupBy && <Field label="Set up by" placeholder="e.g. Jakub Bubnicki" hint={DESCRIPTIONS.setupBy}
                     value={deployment.setup_by ?? ''} onChange={(v) => onField('setup_by', v || null)} />}
            </div>
          </DetailCard>
          <DetailCard title="Conditions &amp; flags" tone="stroke-orange-400" icon={<><path d="M4 22V4" /><path d="M4 4h14l-3 4.500 3 4.500H4" /></>}>
            <div className="divide-y divide-zinc-200 dark:divide-zinc-700 -mt-2">
              <SwitchRow plain label="Bait was used" hint="Say what it was in the tags or comments below." required={ask('bait_use')} checked={!!deployment.bait_use}
                       onChange={(v) => onField('bait_use', ask('bait_use') ? v : v || null)} />
              <SwitchRow plain label="Image dates may be wrong" hint="Turn on if the dates in the images are known to be off and can’t be fixed, for example an unknown or wrong camera clock." checked={!!deployment.timestamp_issues} onChange={(v) => onField('timestamp_issues', v || null)} />
            </div>
          </DetailCard>
        </div>
      </SectionCard>

      <SectionCard title="Grouping and notes" icon={notes.icon} optional total={3} summary={notesSummary} filled={count([groups.length || null, deployment.tags.length || null, deployment.comments])}>
        <div className="space-y-5">
          <DetailCard title="Groups" tone="stroke-violet-400" icon={<><path d="M12 3 2 8l10 5 10-5-10-5z" /><path d="m2 13 10 5 10-5" /><path d="m2 18 10 5 10-5" /></>}>
            <ChipEditor label="Groups" heading="Which set does the deployment belong to?" values={groups} onChange={(v) => onField('deployment_groups', v.length ? v.join(' | ') : null)} addLabel="Add group"
                        placeholder="e.g. season:winter 2025" hint="An array, a grid, a season. Preferably as key:value." empty="No groups added yet." />
          </DetailCard>
          <DetailCard title="Tags" tone="stroke-sky-400" icon={<><path d="M20.6 13.4l-7.2 7.2a2 2 0 0 1-2.8 0L3 13V3h10l7.6 7.6a2 2 0 0 1 0 2.8z" /><path d="M7.5 7.5h.01" /></>}>
            <ChipEditor label="Tags" heading="Short words describing the deployment" values={deployment.tags} onChange={(v) => onField('tags', v)} addLabel="Add tag" placeholder="e.g. forest edge"
                        hint="Use key:value if you like." suggestions={['forest edge', 'bait:food', 'near water']} />
          </DetailCard>
          <DetailCard title="Comments" tone="stroke-orange-400" icon={<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z M8 9h8M8 13h5" />}>
            <p className="text-lg font-semibold text-zinc-900 dark:text-zinc-100 mb-1">Notes about the deployment</p>
            <p className={`${hintClass} mt-0 mb-3`}>{DESCRIPTIONS.deploymentComments}</p>
            <TextAreaField label="Comments" hideLabel value={deployment.comments ?? ''} onChange={(v) => onField('comments', v || null)} />
          </DetailCard>
        </div>
      </SectionCard>
    </div>
    </CamtrapDpContext.Provider>
  )
}

/** The period, then the rest of the fields one section at a time — chosen from a row of buttons, as a segmented control. */
export function DeploymentFormBody({ deployment, timezone, errors, onField, datesGuessed, datesFromLog, collapsible = false, periodOnly = false }: {
  deployment: DeploymentFields; timezone: string; errors: ReturnType<typeof shownErrors>
  onField: <K extends keyof DeploymentFields>(key: K, value: DeploymentFields[K]) => void
  datesGuessed: boolean
  /** The FileTimestampLog the dates were read from, if they were. */
  datesFromLog?: string
  /** The import's look: the period in a card of its own, and the rest of the fields behind an "optional" panel that opens. */
  collapsible?: boolean
  /** With `collapsible`: the period only — the rest of the details have a step of their own. */
  periodOnly?: boolean
}) {
  const [section, setSection] = useState<DetailsSection>('camera')
  const [moreOpen, setMoreOpen] = useState(false)
  // A section with a field that is wrong says so on its button, whichever is open.
  const flagged: Record<DetailsSection, boolean> = {
    camera: Boolean(errors.camera_interval || errors.detection_distance || errors.camera_height || errors.camera_depth || errors.camera_tilt || errors.camera_heading
      || (deployment.camera_height != null && deployment.camera_depth != null)),
    site: false,
    notes: false,
  }
  const details = (
    <>
    <div role="tablist" aria-label="Section of the details" className="grid grid-cols-3 gap-1 p-1 mb-4 rounded-lg bg-zinc-100 dark:bg-zinc-800/70">
      {DETAILS_SECTIONS.map(({ id, label, icon }) => (
        <button key={id} type="button" role="tab" aria-selected={section === id} onClick={() => setSection(id)}
                className={`relative flex flex-col items-center gap-0.5 rounded-md px-2 py-2 text-sm transition-colors ${section === id
                  ? 'bg-white dark:bg-zinc-600 text-zinc-900 dark:text-zinc-50 shadow-sm'
                  : 'text-zinc-500 dark:text-zinc-400 hover:bg-zinc-200/70 dark:hover:bg-zinc-700/60'}`}>
          <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{icon}</svg>
          {label}
          {flagged[id] && <span role="img" aria-label="has a problem" className="absolute top-1.5 right-2 h-2 w-2 rounded-full bg-red-500" />}
        </button>
      ))}
    </div>

    {section === 'camera' && (
      <>
        <FormCard title="Camera">
          <div className="grid grid-cols-2 gap-4">
            <Field label="Camera model" placeholder="e.g. Reconyx-PC800" hint={DESCRIPTIONS.cameraModel}
                   value={deployment.camera_model ?? ''} onChange={(v) => onField('camera_model', v || null)} />
            <Field label="Camera id" placeholder="e.g. P800HG08192031" hint={DESCRIPTIONS.cameraID}
                   value={deployment.camera_id ?? ''} onChange={(v) => onField('camera_id', v || null)} />
            <Field label="Camera delay (s)" type="number" min={0} step={1} placeholder="e.g. 120" hint={DESCRIPTIONS.cameraDelay} error={errors.camera_interval}
                   value={deployment.camera_interval?.toString() ?? ''} onChange={(v) => onField('camera_interval', v ? Number(v) : null)} />
            <Field label="Detection distance (m)" type="number" min={0} step="any" placeholder="e.g. 9.5" hint={DESCRIPTIONS.detectionDistance} error={errors.detection_distance}
                   value={deployment.detection_distance?.toString() ?? ''} onChange={(v) => onField('detection_distance', v ? Number(v) : null)} />
            <Field label="Camera height (m)" type="number" min={0} step="any" placeholder="e.g. 1.2" hint={DESCRIPTIONS.cameraHeight} error={errors.camera_height}
                   value={deployment.camera_height?.toString() ?? ''} onChange={(v) => onField('camera_height', v ? Number(v) : null)} />
            <Field label="Camera depth (m)" type="number" min={0} step="any" placeholder="e.g. 4.8" hint={DESCRIPTIONS.cameraDepth} error={errors.camera_depth}
                   value={deployment.camera_depth?.toString() ?? ''} onChange={(v) => onField('camera_depth', v ? Number(v) : null)} />
            <Field label="Camera tilt (°)" type="number" min={-90} max={90} step={1} placeholder="e.g. -90" hint={DESCRIPTIONS.cameraTilt} error={errors.camera_tilt}
                   value={deployment.camera_tilt?.toString() ?? ''} onChange={(v) => onField('camera_tilt', v ? Number(v) : null)} />
            <Field label="Camera heading (°)" type="number" min={0} max={360} step={1} placeholder="e.g. 225" hint={DESCRIPTIONS.cameraHeading} error={errors.camera_heading}
                   value={deployment.camera_heading?.toString() ?? ''} onChange={(v) => onField('camera_heading', v ? Number(v) : null)} />
          </div>
          {deployment.camera_height != null && deployment.camera_depth != null && (
            <p className="text-xs text-amber-600 dark:text-amber-400 mt-3">Camera height and depth are mutually exclusive — only one should be set.</p>
          )}
        </FormCard>
      </>
    )}

    {section === 'site' && (
      <>
        <FormCard title="Site">
          <div className="grid grid-cols-2 gap-4">
            <SelectField label="Feature type" value={deployment.feature_type ?? ''} options={FEATURE_TYPE_OPTIONS} hint={DESCRIPTIONS.featureType}
                         onChange={(v) => onField('feature_type', (v || null) as FeatureType | null)} />
            <Field label="Habitat" placeholder="e.g. Mixed temperate low-land forest" hint={DESCRIPTIONS.habitat}
                   value={deployment.habitat ?? ''} onChange={(v) => onField('habitat', v || null)} />
            <Field label="Set up by" placeholder="e.g. Jakub Bubnicki" hint={DESCRIPTIONS.setupBy}
                   value={deployment.setup_by ?? ''} onChange={(v) => onField('setup_by', v || null)} />
          </div>
          <div className="grid grid-cols-2 gap-4 mt-4">
            <CheckboxField label="Bait used" hint={DESCRIPTIONS.baitUse} checked={!!deployment.bait_use} onChange={(v) => onField('bait_use', v || null)} />
            <CheckboxField label="Timestamps have issues" hint={DESCRIPTIONS.timestampIssues} checked={!!deployment.timestamp_issues} onChange={(v) => onField('timestamp_issues', v || null)} />
          </div>
        </FormCard>
      </>
    )}

    {section === 'notes' && (
      <>
        <FormCard title="Grouping and notes">
          <div className="grid grid-cols-2 gap-4">
            <Field label="Deployment groups" placeholder="e.g. season:winter 2020 | grid:A1" hint={DESCRIPTIONS.deploymentGroups}
                   value={deployment.deployment_groups ?? ''} onChange={(v) => onField('deployment_groups', v || null)} />
            <Field label="Tags (comma-separated)" placeholder="e.g. forest edge, bait:food" hint={DESCRIPTIONS.deploymentTags}
                   value={deployment.tags.join(', ')} onChange={(v) => onField('tags', v.split(',').map((t) => t.trim()).filter(Boolean))} />
            <div className="col-span-2">
              <Field label="Comments" hint={DESCRIPTIONS.deploymentComments}
                     value={deployment.comments ?? ''} onChange={(v) => onField('comments', v || null)} />
            </div>
          </div>
        </FormCard>
      </>
    )}
    </>
  )
  return (
    <>
    {!collapsible && (
    <div className="flex justify-end mb-3">
      <button type="button" disabled title="Coming soon"
              className="rounded-md border border-zinc-300 dark:border-zinc-600 px-3 py-1.5 text-sm text-zinc-400 dark:text-zinc-500 cursor-not-allowed">
        Import info from Epicollect5 — coming soon
      </button>
    </div>
    )}
    {collapsible ? (
      <FormCard title="Period" description="When the camera was recording.">
        <div className="grid grid-cols-2 gap-4">
          <DateTimeField label="Start" required error={errors.start_date}
                         value={deployment.start_date} onChange={(v) => onField('start_date', stampTimezone(v, timezone))} />
          <DateTimeField label="End" required error={errors.end_date}
                         value={deployment.end_date ?? ''} onChange={(v) => onField('end_date', v ? stampTimezone(v, timezone) : null)} />
        </div>
        {datesGuessed && <p className="mt-3 flex items-center gap-2 rounded-md bg-blue-50 dark:bg-blue-950/30 px-3 py-2 text-xs text-blue-800 dark:text-blue-300"><span aria-hidden="true">ⓘ</span>Filled in from the images' image data — change them if they're wrong</p>}
        {datesFromLog && <p className={hintClass}>The dates were taken from {datesFromLog}, not from the images' EXIF data.</p>}
      </FormCard>
    ) : (
      <FormCard title="Period" description="When the camera was recording. Pick a date from the calendar or type it.">
            <div className="grid grid-cols-2 gap-4">
              <DateTimeField label="Start date" required error={errors.start_date}
                             value={deployment.start_date} onChange={(v) => onField('start_date', stampTimezone(v, timezone))} />
              <DateTimeField label="End date" required error={errors.end_date}
                             value={deployment.end_date ?? ''} onChange={(v) => onField('end_date', v ? stampTimezone(v, timezone) : null)} />
            </div>
            {datesGuessed && <p className={hintClass}>The dates were guessed from the images' EXIF data.</p>}
            {datesFromLog && <p className={hintClass}>The dates were taken from {datesFromLog}, not from the images' EXIF data.</p>}
          </FormCard>
    )}

    {collapsible && periodOnly ? null : collapsible ? (
      <div className="rounded-lg border border-zinc-200 dark:border-zinc-700">
        <button type="button" aria-expanded={moreOpen} onClick={() => setMoreOpen((o) => !o)}
                className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left">
          <span>
            <span className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">More details <span className="font-normal text-zinc-500 dark:text-zinc-400">optional</span></span>
            <span className="block text-xs text-zinc-500 dark:text-zinc-400">Camera, site, grouping and notes. You can fill these in later.</span>
          </span>
          <svg aria-hidden="true" viewBox="0 0 24 24" className={`h-4 w-4 shrink-0 fill-none stroke-current text-zinc-500 transition-transform ${moreOpen ? 'rotate-180' : ''}`} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M6 9l6 6 6-6" /></svg>
        </button>
        {moreOpen && (
          <div className="px-4 pb-4">
            {details}
          </div>
        )}
      </div>
    ) : details}
    </>
  )
}

/** What the image checks found — only the checks that were run have something to say. */
export function ValidationReport({ validation }: { validation: ValidationResult }) {
  return (
    <div className="mt-4 text-sm space-y-1 mb-2">
      {validation.corrupted !== undefined && (
        <p className={validation.corrupted.length ? 'text-red-600 dark:text-red-400' : 'text-emerald-600 dark:text-emerald-400'}>
          {validation.corrupted.length
            ? mark('warning', `${validation.corrupted.length} corrupted image(s): ${validation.corrupted.map((c) => c.path).join(', ')}`)
            : mark('success', 'No corrupted images.')}
        </p>
      )}
      {validation.sequence_issues !== undefined && (
        <p className={validation.sequence_issues.length ? 'text-amber-600 dark:text-amber-400' : 'text-emerald-600 dark:text-emerald-400'}>
          {validation.sequence_issues.length
            ? mark('warning', `${validation.sequence_issues.length} out-of-order shot(s): ${validation.sequence_issues.map((i) => `${i.path_a} (${formatLocal(i.date_a)}) → ${i.path_b} (${formatLocal(i.date_b)})`).join('; ')}`)
            : mark('success', 'Shots are in chronological order.')}
        </p>
      )}
      {validation.cameras !== undefined && (
        <div className={imageCheckPassed('camera', validation) ? 'text-emerald-600 dark:text-emerald-400' : 'text-amber-600 dark:text-amber-400'}>
          {imageCheckPassed('camera', validation) ? (
            <p><Mark kind="success" />Every image was taken by the same camera: <span className="font-mono">{describeCamera(validation.cameras[0])}</span>.</p>
          ) : (
            <>
              {validation.cameras.length > 1 && <p><Mark kind="warning" />The images come from {validation.cameras.length} different cameras:</p>}
              {validation.cameras.length > 0 && (
                <ul className="list-disc ml-6">
                  {validation.cameras.map((c, i) => (
                    <li key={i}>
                      <span className="font-mono">{describeCamera(c)}</span> — {c.count} image(s), e.g. {c.examples.join(', ')}
                    </li>
                  ))}
                </ul>
              )}
              {(validation.cameras_without_info ?? 0) > 0 && <p><Mark kind="warning" />{validation.cameras_without_info} image(s) have no camera information{validation.camera_by?.length ? ` (no ${validation.camera_by.join(' + ')})` : ''}.</p>}
            </>
          )}
          {validation.camera_by && validation.camera_by.length > 0 && (
            <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-1">
              Compared by <span className="font-mono">{validation.camera_by.join(' + ')}</span>{!validation.camera_by.some((f) => /serial/i.test(f)) ? ': without a serial number, two cameras of the same model are not told apart' : ''}. The order is set in Settings › Validation.
            </p>
          )}
          {validation.exiftool === false && (
            <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-1">ExifTool isn't installed, so the EXIF of the images is read with Pillow, which knows only the standard fields and names some of them otherwise: the serial number of the camera, the fields of the camera traps and some dates may be missing. Install ExifTool (it comes with the app) for the full reading.</p>
          )}
        </div>
      )}
      {validation.exif_missing !== undefined && (
        <div className={imageCheckPassed('exif', validation) ? 'text-emerald-600 dark:text-emerald-400' : 'text-amber-600 dark:text-amber-400'}>
          {imageCheckPassed('exif', validation) ? (
            <p><Mark kind="success" />Every image has the EXIF fields expected: {Object.keys(validation.exif_missing).map((f) => exifTagLabel(f).toLowerCase()).join(', ')}.</p>
          ) : (
            <ul className="list-disc ml-6">
              {Object.entries(validation.exif_missing).filter(([, m]) => m.count > 0).map(([f, m]) => (
                <li key={f}>
                  <Mark kind="warning" />{m.count} image(s) without {exifTagLabel(f).toLowerCase()} (<span className="font-mono">{f}</span>), e.g. {m.examples.join(', ')}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
      {validation.duplicates !== undefined && (
        <div className={validation.duplicates.length ? 'text-amber-600 dark:text-amber-400' : 'text-emerald-600 dark:text-emerald-400'}>
          {validation.duplicates.length === 0 ? (
            <p><Mark kind="success" />No duplicate images.</p>
          ) : (
            <>
              <p><Mark kind="warning" />{validation.duplicates.length} group(s) of duplicate images ({validation.duplicates.reduce((n, g) => n + g.files.length - 1, 0)} extra copies):</p>
              <ul className="list-disc ml-6">
                {validation.duplicates.map((g, i) => <li key={i} className="font-mono">{g.files.join(' = ')}</li>)}
              </ul>
            </>
          )}
        </div>
      )}
      {validation.duplicates_in_project !== undefined && (
        <div className={validation.duplicates_in_project.length ? 'text-amber-600 dark:text-amber-400' : 'text-emerald-600 dark:text-emerald-400'}>
          {validation.duplicates_in_project.length === 0 ? (
            <p><Mark kind="success" />No image was imported before into the research project.</p>
          ) : (
            <>
              <p><Mark kind="warning" />{validation.duplicates_in_project.length} image(s) already imported into the research project:</p>
              <ul className="list-disc ml-6">
                {validation.duplicates_in_project.slice(0, 20).map((d, i) => (
                  <li key={i} className="font-mono">{d.file} — in {d.deployment_id} ({d.collection}){d.original ? ` as ${d.original}` : ''}</li>
                ))}
                {validation.duplicates_in_project.length > 20 && <li>… and {validation.duplicates_in_project.length - 20} more</li>}
              </ul>
            </>
          )}
        </div>
      )}
      {validation.subdirectories !== undefined && (
        <p className={validation.subdirectories.length ? 'text-amber-600 dark:text-amber-400' : 'text-emerald-600 dark:text-emerald-400'}>
          {validation.subdirectories.length
            ? mark('warning', `Images are spread across ${validation.subdirectories.length} subfolder(s): ${validation.subdirectories.join(', ')}`)
            : mark('success', 'No subfolders other than the camera’s own.')}
        </p>
      )}
    </div>
  )
}

/** What the postvalidation found — only the checks that were run have something to say. */
/** How the images were compared with the camera of the deployment — by which fields of its record, or with the model of the deployment when it has none —
 * and, when the record has no make and model or other ones, the offer to keep the ones the images say in it. */
/** Whether the record of the camera of the deployment can take the make and the model the images say: when it lacks them (`lacking`: "make", "model"), or
 * has other ones. Null when there is nothing to offer — no record, nothing said by the images, or the record already has them: a record compared by its
 * serial number may have the very make and model the images say. */
export function cameraOffer(result: DeploymentCheckResult) {
  if (result.camera_mismatches === undefined) return null
  const found = result.camera_found
  const record = result.camera_record
  const lacking = (record === undefined ? (result.camera_by?.includes('Make') ? [] : ['make', 'model']) : [!record?.make && 'make', !record?.model && 'model'].filter(Boolean)) as string[]
  const same = (a?: string | null, b?: string | null) => (a ?? '').replace(/\s+/g, ' ').trim().toLowerCase() === (b ?? '').replace(/\s+/g, ' ').trim().toLowerCase()
  const differs = record === undefined ? result.camera_mismatches.length > 0 : !same(record?.make, found?.make) || !same(record?.model, found?.model)
  if (!result.camera_label || !found?.model || !(lacking.length || differs)) return null
  return { camera: result.camera_label, found, record: record ?? null, lacking, foundText: [found.make, found.model].filter(Boolean).join(' '), recordText: [record?.make, record?.model].filter(Boolean).join(' ') }
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
/** The day of a timestamp, as it is written in it — "12 Oct 2026" —, with no time zone moving it. */
const dayOf = (iso: string) => { const [y, m, d] = iso.slice(0, 10).split('-').map(Number); return `${d} ${MONTHS[m - 1]} ${y}` }
/** How far apart two timestamps are, signed and roughly: "−6 years", "+3 days", "−2 hours". */
function roughly(from: string, to: string) {
  const ms = new Date(to.slice(0, 19)).getTime() - new Date(from.slice(0, 19)).getTime()
  const sign = ms < 0 ? '−' : '+', abs = Math.abs(ms), day = 86_400_000
  const [n, unit] = abs >= 330 * day ? [Math.round(abs / (365.25 * day)), 'year'] : abs >= day ? [Math.round(abs / day), 'day'] : [Math.round(abs / 3_600_000), 'hour']
  return `${sign}${n} ${unit}${n === 1 ? '' : 's'}`
}

/** The repairs the checks of a deployment lead to, as cards: updating the camera with the make and the model the images say, and fixing the dates of the
 * images when some fall outside the deployment's. */
export function deploymentFixes(result: DeploymentCheckResult, deployment: { start_date?: string | null; end_date?: string | null }, how: {
  keepCamera: (label: string, make: string | null, model: string | null) => Promise<void>
  /** How updating the camera went: 'no', 'keeping', 'kept', or why it could not be. */
  cameraState: string
  fixDates: () => void
}): Fix[] {
  const fixes: Fix[] = []
  const offer = cameraOffer(result)
  if (offer) {
    const { camera, found, record, lacking } = offer
    const images = result.checked_count, single = (result.camera_models_found?.length ?? 0) === 1
    const kept = how.cameraState === 'kept', keeping = how.cameraState === 'keeping', failed = !['no', 'keeping', 'kept'].includes(how.cameraState)
    fixes.push({
      key: 'camera', tone: 'blue', subject: `Camera ${camera} · Metadata`, kind: '1-click fix',
      title: lacking.length ? `Complete the missing camera ${lacking.join(' & ')} from the EXIF` : 'Replace the camera make & model with the EXIF’s',
      description: <>{lacking.length
        ? <>The record of camera {camera} has no {lacking.join(' or ')} to compare the images with; </>
        : <>The record of camera {camera} says {offer.recordText}; </>}
        {single ? <>the EXIF of all {images.toLocaleString('en-US')} images says one make and model.</> : <>the EXIF of most of the images says another.</>}</>,
      changes: [{ label: 'Make', before: record?.make ?? null, after: found.make ?? '—' }, { label: 'Model', before: record?.model ?? null, after: found.model ?? '—' }],
      action: (
        <button type="button" className={`${btnPrimary} flex items-center gap-2`} disabled={keeping || kept} onClick={() => void how.keepCamera(camera, found.make, found.model)}>
          {keeping ? <SmallSpinner /> : <svg aria-hidden="true" viewBox="0 0 24 24" className="h-4 w-4 fill-none stroke-current" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5" /></svg>}
          {kept ? `Applied to camera ${camera}` : keeping ? 'Updating…' : `Apply to camera ${camera}`}
        </button>
      ),
      outcome: kept ? <p role="status" className="text-sm text-emerald-600 dark:text-emerald-400"><Mark kind="success" />Camera {camera} was updated with the make and model of the images: run the checks again to compare with them.</p>
        : failed ? <p role="alert" className="text-sm text-red-600 dark:text-red-400">{how.cameraState}</p> : undefined,
    })
  }
  const outside = [...new Set((result.out_of_range ?? []).map((o) => o.path))].length
  if (outside > 0) {
    const span = result.images_span
    const allOutside = span !== undefined && outside >= span.dated
    const start = deployment.start_date, end = deployment.end_date
    fixes.push({
      key: 'dates', tone: 'amber', subject: `${outside.toLocaleString('en-US')} ${outside === 1 ? 'image' : 'images'} · Timestamps`, kind: 'Needs review',
      title: 'Image dates fall outside the deployment’s dates',
      description: allOutside
        ? <>All {outside.toLocaleString('en-US')} image dates are outside the deployment’s — a camera clock that went wrong?</>
        : <>{outside.toLocaleString('en-US')} of the images were taken outside the deployment’s dates — a camera clock that went wrong, or images of another deployment?</>,
      changes: [
        ...(start && end ? [{ label: 'Deployment', after: `${dayOf(start)} – ${dayOf(end)}` }] : []),
        ...(span ? [{ label: 'Detected EXIF', after: `${dayOf(span.first)} – ${dayOf(span.last)}${allOutside && start ? ` (${roughly(start, span.first)})` : ''}` }] : []),
      ],
      action: (
        <button type="button" className="flex items-center gap-2 rounded-lg border border-amber-400 px-4 py-2 text-sm font-semibold text-amber-700 hover:bg-amber-50 dark:border-amber-700 dark:text-amber-300 dark:hover:bg-amber-950/40" onClick={how.fixDates}>
          <svg aria-hidden="true" viewBox="0 0 24 24" className="h-4 w-4 fill-none stroke-current" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></svg>
          Fix the dates and times…
        </button>
      ),
    })
  }
  return fixes
}

export function CameraComparison({ result, onKeepCamera, withOffer = true }: {
  result: DeploymentCheckResult
  /** Keeps in the record of the camera the make and the model the images say. */
  onKeepCamera?: (label: string, make: string | null, model: string | null) => Promise<void>
  /** Whether the offer to update the camera is made here: not where it is one of the available fixes. */
  withOffer?: boolean
}) {
  const [kept, setKept] = useState<'no' | 'keeping' | 'kept' | string>('no')
  if (result.camera_mismatches === undefined) return null
  const made = cameraOffer(result)
  const offer = Boolean(withOffer && onKeepCamera && made)
  const { found, lacking = [], foundText = '', recordText = '' } = made ?? {}
  const camera = result.camera_label
  return (
    <div className="space-y-1 text-sm">
      {offer && kept !== 'kept' && (
        <Notice kind="warning" action={
          <button type="button" className={`${btnOutline} shrink-0`} disabled={kept === 'keeping'}
                  onClick={async () => { setKept('keeping'); try { await onKeepCamera!(camera!, found!.make, found!.model); setKept('kept') } catch (e) { setKept(e instanceof Error ? e.message : 'The camera could not be updated.') } }}>
            {kept === 'keeping' ? 'Updating…' : `Update camera ${camera}`}
          </button>
        }>
          {lacking.length
            ? <span>The information of camera <strong>{camera}</strong> is incomplete: its {lacking.join(' and ')} {lacking.length > 1 ? 'are' : 'is'} missing. According to the images, the make and model are <strong>{foundText}</strong>. Would you like to update camera <strong>{camera}</strong> with them?</span>
            : <span>Camera <strong>{camera}</strong> is a <strong>{recordText}</strong>, but according to the images the make and model are <strong>{foundText}</strong>. Would you like to update camera <strong>{camera}</strong> with them?</span>}
          {kept !== 'no' && kept !== 'keeping' && <span role="alert" className="mt-1 block text-red-600 dark:text-red-400">{kept}</span>}
        </Notice>
      )}
      {kept === 'kept' && <p role="status" className="text-emerald-600 dark:text-emerald-400"><Mark kind="success" />Camera {camera} was updated with the make and model of the images: run the checks again to compare with them.</p>}
      <p className="text-xs text-zinc-500 dark:text-zinc-400" aria-label="How the camera was compared">
        {result.camera_by?.length
          ? <>Compared with the record of camera {result.camera_label} by <span className="font-mono">{result.camera_by.join(' + ')}</span>.</>
          : result.camera_label
            ? <>The record of camera {result.camera_label} says nothing to compare with: the images are compared with the model of the deployment.</>
            : <>The camera of the deployment is not one of the cameras of the research project: the images are compared with the model of the deployment.</>}
      </p>
    </div>
  )
}

export function DeploymentCheckReport({ result, toleranceHours, onKeepCamera }: {
  result: DeploymentCheckResult; toleranceHours: string
  /** Keeps in the record of the camera the make and the model the images say: offered when it has none, or another. */
  onKeepCamera?: (label: string, make: string | null, model: string | null) => Promise<void>
}) {
  const expectedText = Object.values(result.camera_expected ?? {}).filter(Boolean).join(' ')
  return (
    <div className="mt-4 text-sm space-y-1 mb-2">
      {(['deployment_id', 'collection_name', 'collection_prefix', 'location', 'sd_card', 'photo_count'] as const).map((key) => {
        const check = result[key]
        return check === undefined ? null : (
          <p key={key} className={check.ok ? 'text-emerald-600 dark:text-emerald-400' : 'text-amber-600 dark:text-amber-400'}>
            <Mark kind={check.ok ? 'success' : 'warning'} />{check.message}
          </p>
        )
      })}
      {STATISTIC_CHECKS.map((key) => {
        const stat = result[key]
        return stat === undefined ? null : (
          <div key={key} className={stat.skipped ? 'text-zinc-500 dark:text-zinc-400' : stat.ok ? 'text-emerald-600 dark:text-emerald-400' : 'text-amber-600 dark:text-amber-400'}>
            <p><Mark kind={stat.skipped ? 'info' : stat.ok ? 'success' : 'warning'} />{stat.message}</p>
            {stat.history.length > 0 && (
              <p className="text-xs ml-5 text-zinc-500 dark:text-zinc-400 font-mono">
                {stat.history.map((h) => `R${String(h.revision).padStart(4, '0')}: ${Number.isInteger(h.value) ? h.value : h.value.toFixed(1)}`).join(' · ')}
              </p>
            )}
          </div>
        )
      })}
      {result.stopped_early && <p className="text-sky-700 dark:text-sky-300" aria-label="The camera stopped"><Mark kind="info" />{stoppedEarlyText(result.stopped_early)}</p>}
      {result.out_of_range !== undefined && (
        result.out_of_range.length === 0 ? (
          <p className="text-emerald-600 dark:text-emerald-400">
            <Mark kind="success" />No image before the start or after the card was collected, and the first at the start (± {result.tolerance_hours ?? toleranceHours} h).
          </p>
        ) : (
          <div className="text-amber-600 dark:text-amber-400">
            <p><Mark kind="warning" />{result.out_of_range.length} image(s) outside the deployment's dates (± {result.tolerance_hours ?? toleranceHours} h):</p>
            <ul className="list-disc ml-6">
              {result.out_of_range.map((o) => (
                <li key={o.path}>
                  <span className="font-mono">{o.path}</span> — {formatLocal(o.date)}, {RANGE_RULE_LABELS[o.rule ?? 'between']}{o.expected ? ` (${o.expected.replace(/\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2})?/g, (m) => formatLocal(m.replace(" ", "T")))})` : ''}
                </li>
              ))}
            </ul>
          </div>
        )
      )}
      {result.camera_mismatches !== undefined && (
        <>
          <p className={result.camera_mismatches.length ? 'text-amber-600 dark:text-amber-400' : 'text-emerald-600 dark:text-emerald-400'}>
            {result.camera_mismatches.length
              ? mark('warning', result.camera_by?.length === 1 && /serial/i.test(result.camera_by[0])
                ? `${result.camera_mismatches.length} image(s) say another serial number than ${result.camera_label ? `camera ${result.camera_label}` : 'the camera'} has (${expectedText}): ${result.camera_mismatches.slice(0, 5).map((m) => `${m.path} says ${m.detected}`).join(', ')}${result.camera_mismatches.length > 5 ? '…' : ''}. If that is this camera, write it as its serial number (Settings › Entities › Cameras).`
                : `${result.camera_mismatches.length} image(s) of another camera than ${result.camera_label ? `camera ${result.camera_label}` : 'the one declared'} (${expectedText || '—'}): ${result.camera_mismatches.slice(0, 5).map((m) => `${m.path} (${m.detected})`).join(', ')}${result.camera_mismatches.length > 5 ? '…' : ''}`)
              : mark('success', result.camera_by?.length ? `The images are of camera ${result.camera_label} (${expectedText}).` : 'No camera-model mismatches with the declared camera.')}
          </p>
          <CameraComparison result={result} onKeepCamera={onKeepCamera} />
          <p className={(result.camera_models_found?.length ?? 0) > 1 ? 'text-amber-600 dark:text-amber-400' : 'text-emerald-600 dark:text-emerald-400'}>
            {(result.camera_models_found?.length ?? 0) > 1
              ? mark('warning', `${result.camera_models_found!.length} distinct camera models found across images: ${result.camera_models_found!.join(', ')}`)
              : mark('success', 'All images share the same camera model.')}
          </p>
        </>
      )}
    </div>
  )
}

/** What is filled in from the previous revision of the same deployment: its camera setup, site and notes — everything but what
 * is each revision's own (the id, the start and end dates, whether its timestamps had issues) and the location's (its coordinates). */
export const FILLED_FROM_PREVIOUS = [
  'camera_interval', 'detection_distance', 'camera_height', 'camera_depth', 'camera_tilt', 'camera_heading',
  'feature_type', 'habitat', 'setup_by', 'bait_use', 'deployment_groups', 'tags', 'comments',
] as const satisfies readonly (keyof DeploymentFields)[]

/** `current` filled in from the same deployment's previous revision, keeping its own id, location and dates. The camera model and id
 * only fill in what the images did not give, as what they say is more reliable than what was written down before. */
export function fillFromPreviousRevision(current: DeploymentFields, previous: DeploymentFields): DeploymentFields {
  return {
    ...current, ...Object.fromEntries(FILLED_FROM_PREVIOUS.map((k) => [k, previous[k]])), tags: previous.tags ?? [],
    comments: withoutAccepted(previous.comments),
    camera_model: current.camera_model || previous.camera_model, camera_id: current.camera_id || previous.camera_id,
  }
}

/** Whether a visit says anything of the camera and the site: one that could not be made — not revised — or that is only a record of an unknown revision has nothing to say. */
export const visitApplies = (v: StoredVisit) => !['not revised', 'no revisada', 'no revisado'].includes(String(v.camera_status ?? '').toLowerCase()) && (v.actions ?? []).length > 0

/** The details of a deployment as its sources say them together: what the **previous deployment** of the location says first, overwritten with what the **visit** says — only the values that
 * are not empty —. A visit that does not apply (not visited, unknown) says nothing. The dates, the id and the location are the deployment's own. */
export function mergedDetails(d: DeploymentFields, previous: DeploymentFields | null, closed: ClosedVisit | null): DeploymentFields {
  const emptied: DeploymentFields = { ...d, ...Object.fromEntries(FILLED_FROM_PREVIOUS.map((k) => [k, EMPTY_DEPLOYMENT_FIELDS[k]])) }
  const withPrevious = previous ? fillFromPreviousRevision(emptied, previous) : emptied
  return closed && visitApplies(closed.visit) ? fillFromClosedVisit(withPrevious, closed) : withPrevious
}

/** The groups of fields a deployment's details are made of, as a source can fill them in. */
const DETAIL_GROUPS: { label: string; keys: (keyof DeploymentFields)[] }[] = [
  { label: 'the camera', keys: ['camera_id', 'camera_model'] }, { label: 'who set it up', keys: ['setup_by'] },
  { label: 'mounting', keys: ['camera_height', 'camera_depth', 'camera_tilt'] }, { label: 'direction', keys: ['camera_heading'] },
  { label: 'detection', keys: ['camera_interval', 'detection_distance'] }, { label: 'site', keys: ['feature_type', 'habitat', 'bait_use', 'timestamp_issues'] },
  { label: 'groups', keys: ['deployment_groups', 'tags'] }, { label: 'notes', keys: ['comments'] },
]

/** What a source gives of the details: how many fields have a value, and which parts of the form they are ("the camera, mounting and site"). */
export function detailsFound(given: DeploymentFields): { count: number; parts: string } {
  const has = (k: keyof DeploymentFields) => {
    const v = given[k]
    return Array.isArray(v) ? v.length > 0 : v !== null && v !== undefined && v !== '' && v !== EMPTY_DEPLOYMENT_FIELDS[k]
  }
  const groups = DETAIL_GROUPS.map((g) => ({ label: g.label, n: g.keys.filter(has).length })).filter((g) => g.n > 0)
  const labels = groups.map((g) => g.label)
  return { count: groups.reduce((n, g) => n + g.n, 0), parts: labels.length > 1 ? `${labels.slice(0, -1).join(', ')} and ${labels[labels.length - 1]}` : (labels[0] ?? '') }
}

interface Props {
  /** A run left unfinished by an earlier visit (see ResumeSessionsPage) —
   * its origin, source folder and scan are restored, and, if it had got as far as
   * the deployment's details, those too. It picks up at the images, whose checks are
   * run again; at the origin when the session doesn't say it, or it isn't there now. */
  resumeSession?: SessionSummary
  /** The visit this import starts from — the research project and the visit whose card was collected are chosen for you. */
  closedVisit?: ClosedVisitTarget
  /** The research project this import starts from — chosen for you, to pick the revision of its closed visits. */
  researchProject?: string
  /** Offered once a deployment is imported: goes to the upload page, on the collection it went into. */
  onUpload?: (target: UploadTarget) => void
  /** Opens the settings — where the owner and publisher written into the images are set — on a section when given one. */
  onOpenSettings?: (section?: 'epicollect' | 'general' | 'projects' | 'locations' | 'sdcards', researchProjectId?: string, item?: string) => void
  /** Whether the settings are open over the wizard: what they hold is read again once they close. */
  settingsOpen?: boolean
  /** Goes back to the menu — what Back does on the first step. */
  onBack?: () => void
  /** Once a deployment is saved: back to the menu of the deployments, and back to the main menu. */
  onDeploymentsMenu?: () => void
  onMainMenu?: () => void
  /** Goes to Register visits on a research project: what is done when there is no visit to link the deployment to. */
  onRegisterVisits?: (researchProjectId: string) => void
  /** This is one of several deployments imported one after another: where it is in the queue, and what to do to go on, skip it or stop. */
  queue?: DeploymentQueue
}

/** The deployments of a queue, imported one after another: this is `index` of `total` (from 0); `next` is the one after it, if there is one. The folder of the images
 * of the one before gives where to look for this one: `parentFolder`, which is told with `onFolder` when a folder is scanned. */
export interface DeploymentQueue {
  index: number; total: number; current: string; next: string | null
  parentFolder: string | null; onFolder: (folder: string) => void
  onNext: () => void; onSkip: () => void; onStop: () => void
}

// Blank credentials: the backend uses the ones saved in the settings.
export const NO_CREDENTIALS: TrapperCredentials = {}

export default function ImportDeploymentPage({ resumeSession, closedVisit, researchProject, queue, onUpload, onOpenSettings, settingsOpen = false, onBack, onDeploymentsMenu, onMainMenu, onRegisterVisits }: Props) {
  const [step, setStep] = useState(0)

  // The Trapper account is the one saved in the settings: nothing is asked for here, and the backend
  // fills in the blank credentials from it.
  const [account, setAccount] = useState<TrapperAccount | null>(null)
  const [conn, setConn] = useState<{ status: ConnStatus; message: string }>({ status: 'idle', message: '' })

  const [researchProjects, setResearchProjects] = useState<ResearchProject[]>([])
  // This run's session on disk (see services.session_store) — null until the
  // source folder is scanned, which is when it's first created.
  const [taskId, setTaskId] = useState<string | null>(resumeSession?.task_id ?? null)

  // What the images say of the deployment — its dates and camera — read when the details are asked for, not when the folder is scanned.
  const [guess, setGuess] = useState<GuessedDetails | null>(null)
  const [guessing, setGuessing] = useState(false)
  const guessedFor = useRef<string | null>(null)
  const [sourceDir, setSourceDir] = useState('')
  // Where the images are: on the camera's memory card — copied to a temporary folder of this computer, and then processed as any local folder — or in a folder already.
  const [imageSource, setImageSource] = useState<'sd' | 'folder' | null>(null)
  const [cardDir, setCardDir] = useState('')
  const [copying, setCopying] = useState(false)
  const [copyProgress, setCopyProgress] = useState<{ copied: number; files: number } | null>(null)
  const [copyError, setCopyError] = useState<string | null>(null)
  const [cardCopy, setCardCopy] = useState<string | null>(null)
  const cardCopyRef = useRef<string | null>(null)
  // What happened when the card was ejected after its copy.
  const [ejected, setEjected] = useState<{ ejected: boolean; message: string } | null>(null)
  const [browsing, setBrowsing] = useState(false)
  const [browseError, setBrowseError] = useState<string | null>(null)
  const [scan, setScan] = useState<ScanResult | null>(null)
  const [scanning, setScanning] = useState(false)
  const [scanError, setScanError] = useState<string | null>(null)

  // Step "validate": opt-in checks over the scanned folder's images.
  const [imageChecks, setImageChecks] = useState<Set<ImageCheck>>(new Set(['corrupted', 'sequence', 'structure', 'camera', 'exif', 'duplicates']))
  const [requiredImageChecks, setRequiredImageChecks] = useState<Set<ImageCheck>>(new Set())
  const [validating, setValidating] = useState(false)
  const [checkProgress, setCheckProgress] = useState<ImageCheckProgress | null>(null)
  // While the checks run, how far each one is, as the server tells it: of the images and of the deployment.
  const [imageCheckStates, setImageCheckStates] = useState<Partial<Record<string, 'running' | 'done'>>>({})
  const [deploymentCheckStates, setDeploymentCheckStates] = useState<Partial<Record<string, 'running' | 'done'>>>({})
  const [validation, setValidation] = useState<ValidationResult | null>(null)
  const [validationError, setValidationError] = useState<string | null>(null)

  // Step "origin": where the images were taken — a research project and
  // one of its locations, both kept in the local collections folder. Each
  // is picked from what's there or added: by hand, or filled in from
  // Trapper. `origin` holds the resolved choice.
  const [origin, setOrigin] = useState({ researchProject: '', locationId: '', locationName: '', timezone: '' })
  const [localProjects, setLocalProjects] = useState<LocalResearchProject[]>([])
  const [selectedProjectId, setSelectedProjectId] = useState('')
  const { project: defaultProject } = useDefaultResearchProject(settingsOpen)
  const [revisionPick, setRevisionPick] = useState<number | null>(null)
  // What the collection's FileTimestampLog and FieldworkLog say of this deployment, once its id is known.
  const [logEntry, setLogEntry] = useState<LogEntry | null>(null)
  const defaultProjectApplied = useRef(false)
  const [addingProject, setAddingProject] = useState(false)
  const [projectSource, setProjectSource] = useState<OriginSource | null>(null)
  // The new research project's form, in Trapper's own "Add research project" fields.
  const [projectDraft, setProjectDraft] = useState(EMPTY_RESEARCH_PROJECT)
  const [trapperProjectPks, setTrapperProjectPks] = useState<string[]>([])
  const [savingProject, setSavingProject] = useState(false)
  const [localLocations, setLocalLocations] = useState<LocalLocation[]>([])
  const [selectedLocationId, setSelectedLocationId] = useState('')
  // The visits of the research project that left a camera, whose card was collected, and have no deployment yet — null until they are read — and the one this deployment is of.
  const [closedVisits, setClosedVisits] = useState<ClosedVisit[] | null>(null)
  const [linkedVisit, setLinkedVisit] = useState<ClosedVisit | null>(null)
  // Fix dates and times, opened over the wizard from the results of the checks — the wizard stays as it is under it.
  const [fixingDates, setFixingDates] = useState(false)
  const [originError, setOriginError] = useState<string | null>(null)

  // Step "checks"/"import": where the deployment's collection is kept locally by
  // default — <collections folder>/<research project id>/<R0003> — and whether it's there.
  // The folder where this deployment is already kept, if it is — importing it again would be refused.
  const [existingFolder, setExistingFolder] = useState<string | null>(null)
  // The closest earlier revision of this deployment, if one was kept — to offer filling the form in from it.
  const [previousRevision, setPreviousRevision] = useState<PreviousDeployment | null>(null)
  const [filledFrom, setFilledFrom] = useState<string | null>(null)
  // Where the camera, site and notes come from — the visit, the previous deployment or the user — once one is picked; the visit before that, if there is one.
  const [detailsPick, setDetailsPick] = useState<'visit' | 'previous' | 'log' | 'manual' | null>(null)
  // The SD card the images come from, as the user says it: the cards of the settings are offered. It is checked against the visit's.
  const [sdCards, setSdCards] = useState<SdCard[]>([])
  const [sdCard, setSdCard] = useState('')
  // The entry of the Epicollect5 form that gives the period, and fills the camera, site and notes in.
  // Whether the settings turn Epicollect5 on — until they say so, nothing of it is offered.
  const [epicollectOn, setEpicollectOn] = useState(false)
  // The entry the Epicollect5 project holds for the location and revision, once looked up. There is one: if it has several, the newest is the one.
  const [epicollectEntry, setEpicollectEntry] = useState<EpicollectEntry | null>(null)
  const [epicollectDone, setEpicollectDone] = useState(false)
  // Whether the camera, site and notes of the entry have been imported — the dates are not part of that: they come from the source picked.
  const [epicollectImported, setEpicollectImported] = useState(false)
  // Where the period comes from; a source picked by hand is not changed by what is found later.
  const [dateSource, setDateSource] = useState<DateSource | undefined>(undefined)
  const sourcePicked = useRef(false)
  // Why the lookup found nothing to offer: Epicollect5 holds no entry for it (the empty string), or could not be read (what it said). Null while unknown or when there is something.
  const [epicollectMissing, setEpicollectMissing] = useState<string | null>(null)
  const [epicollectMessage, setEpicollectMessage] = useState<{ kind: 'info' | 'error'; text: string } | null>(null)
  const [plannedCollection, setPlannedCollection] = useState<CollectionPath | null>(null)
  const [plannedCollectionError, setPlannedCollectionError] = useState<string | null>(null)

  const [deployment, setDeployment] = useState<DeploymentFields>(EMPTY_DEPLOYMENT_FIELDS)
  const [revision, setRevision] = useState('')
  const [timezone, setTimezone] = useState('')
  // Both belong to the location (see LocationTimeSettings): the deployment only reads them from it.
  // null: the location doesn't say (it was kept before this was asked), so the setting's default stands.
  const [ignoreDstChoice, setIgnoreDst] = useState<boolean | null>(null)
  // The revision starts as the next one expected for the location, until it is typed.
  const revisionTouched = useRef(false)
  const [revisionHint, setRevisionHint] = useState<string | null>(null)
  const [savingDetails, setSavingDetails] = useState(false)

  // Step "checks": opt-in checks of the images against the deployment's own
  // fields, once it's known.
  const [deploymentChecks, setDeploymentChecks] = useState<Set<DeploymentCheck>>(new Set(ALL_DEPLOYMENT_CHECKS))
  // Which checks the settings page turns on, and the tolerance and the statistical parameters the postvalidation uses — read again
  // when the validate and postvalidation steps are shown, since the settings can change meanwhile.
  const [checkSettings, setCheckSettings] = useState<WizardSettings>(DEFAULT_CHECK_SETTINGS)
  // Whether the checks of this import have started as the settings say (see startingChecks): once, so what the user changes in it is kept.
  const checksStarted = useRef(false)
  const [preprocessSteps, setPreprocessSteps] = useState<Set<PreprocessStep>>(new Set(['rename', 'resize', 'metadata']))
  // Set the moment a value is edited here (a ref, so a settings response arriving meanwhile never puts it back).
  const preprocessTouched = useRef(false)
  const [exiftool, setExiftool] = useState<boolean | null>(null) // whether ExifTool is installed; null until known
  const [requiredDeploymentChecks, setRequiredDeploymentChecks] = useState<Set<DeploymentCheck>>(new Set(DEFAULT_REQUIRED_DEPLOYMENT_CHECKS))
  const [checkingDeployment, setCheckingDeployment] = useState(false)
  const [deploymentCheck, setDeploymentCheck] = useState<DeploymentCheckResult | null>(null)
  const [accepted, setAccepted] = useState<Acceptances>({})
  // Keeps in the record of the camera of the deployment the make and the model its images say (see CameraComparison).
  const keepCamera = async (label: string, make: string | null, model: string | null) => { if (selectedProjectId) await api.cameraIdentity(selectedProjectId, label, make, model) }
  // The repairs offered beside the checks of the deployment: whether they are shown, and how updating the camera went.
  const [fixesOpen, setFixesOpen] = useState(false)
  const [cameraFix, setCameraFix] = useState<'no' | 'keeping' | 'kept' | string>('no')
  useEffect(() => setCameraFix('no'), [deploymentCheck])
  const [deploymentCheckError, setDeploymentCheckError] = useState<string | null>(null)
  // Which section of the checks is open: 1 to choose them, 2 for how they went.
  const [checksOpen, setChecksOpen] = useState(1)
  const [deploymentCheckReport, setDeploymentCheckReport] = useState<Report | null>(null)

  // The preprocessing runs in its own step and leaves the deployment pending; the import step then consolidates (seals) it.
  const [preprocessing, setPreprocessing] = useState(false)
  const [preprocessEvents, setPreprocessEvents] = useState<ImportEvent[]>([])
  // how far Add metadata has gone, batch by batch, for its bar and its time left
  const [metadataTiming, setMetadataTiming] = useState<BatchTiming | null>(null)
  // Whether the results of the preprocessing were gone over: step 2 shuts, and the saving opens.
  const [resultsDone, setResultsDone] = useState(false)
  const [preprocessError, setPreprocessError] = useState<string | null>(null)
  const [preprocessed, setPreprocessed] = useState<ImportEvent | null>(null)
  const [savedOpen, setSavedOpen] = useState(false)
  const [importing, setImporting] = useState(false)
  const [events, setEvents] = useState<ImportEvent[]>([])
  const [importError, setImportError] = useState<string | null>(null)
  const [destDir, setDestDir] = useState<string | null>(null)
  // the path of the saved deployment was copied
  const [copied, setCopied] = useState(false)

  const stepKey = STEPS[step]?.key
  // The origin (where) and the dates and details (when, camera, site) are two steps of what the deployment is: they share what is looked up.
  const inOrigin = stepKey === 'origin' || stepKey === 'dates'

  // The images screen is three steps: the folder, the checks, their results. The one open, and the furthest reached.
  const [imagesOpen, setImagesOpen] = useState(1)
  const [imagesReached, setImagesReached] = useState(1)
  const [imagesReport, setImagesReport] = useState<Report | null>(null)
  // The origin screen is two steps: where, and when. The one open, and the furthest reached.
  const [originOpen, setOriginOpen] = useState(1)
  const [originReached, setOriginReached] = useState(1)
  function openImagesStep(n: number) { setImagesOpen(n); setImagesReached((r) => Math.max(r, n)) }

  useEffect(() => {
    if (stepKey !== 'images' && stepKey !== 'checks' && stepKey !== 'prepare') return
    let cancelled = false
    api.getSettings()
      .then((s) => {
        if (cancelled) return
        setSdCards(s.FIELDWORK?.sd_cards ?? [])
        setCheckSettings({ VALIDATION: s.VALIDATION, POSTVALIDATION: s.POSTVALIDATION, PREPROCESSING: s.PREPROCESSING })
        if (!checksStarted.current) {
          // each check starts as the settings say: required, warn or skip (unticked)
          const start = startingChecks({ VALIDATION: s.VALIDATION, POSTVALIDATION: s.POSTVALIDATION, PREPROCESSING: s.PREPROCESSING })
          setImageChecks(start.image); setRequiredImageChecks(start.requiredImage); setDeploymentChecks(start.deployment); setRequiredDeploymentChecks(start.requiredDeployment)
          checksStarted.current = true
        }
        // What can be edited in the wizard starts from the settings, until it has been.
        if (!preprocessTouched.current) setPreprocessSteps(new Set((['rename', 'resize', 'metadata'] as const).filter((step) => s.PREPROCESSING[step])))
      })
      .catch(() => { /* the settings can't be read: every check stays shown */ })
    return () => { cancelled = true }
  }, [stepKey])

  // Adding metadata needs ExifTool: find out when the preprocessing is listed.
  useEffect(() => {
    if (stepKey !== 'prepare') return
    let cancelled = false
    api.exiftoolStatus()
      .then((s) => { if (!cancelled) setExiftool(s.available) })
      .catch(() => { if (!cancelled) setExiftool(null) })
    return () => { cancelled = true }
  }, [stepKey])

  // What is shown — and so run — is what the settings turn on.
  const shownImageChecks = IMAGE_CHECK_OPTIONS.filter((o) => checkSettings.VALIDATION[o.value])
  // The checks against the visit are only there when the deployment is of one.
  const shownDeploymentChecks = DEPLOYMENT_CHECK_OPTIONS.filter((o) => checkSettings.POSTVALIDATION[o.value] && (linkedVisit || (o.value !== 'sd_card' && o.value !== 'photo_count')))
  const runnableImageChecks = shownImageChecks.map((o) => o.value).filter((c) => imageChecks.has(c))
  const runnableDeploymentChecks = shownDeploymentChecks.map((o) => o.value).filter((c) => deploymentChecks.has(c))

  // What is done to the images: the steps chosen, less the metadata if ExifTool isn't there to write it.
  const preSettings = checkSettings.PREPROCESSING
  const ignoreDst = ignoreDstChoice ?? preSettings.ignore_dst
  const effectivePreprocessSteps = new Set([...preprocessSteps].filter((step) => step !== 'metadata' || exiftool !== false))
  const startDay = (guess?.start_date ?? '').slice(0, 10).replace(/-/g, '')
  const exampleImageName = `${deployment.deployment_id || 'R0003-DONA_01'}__${startDay || 'YYYYMMDD'}_1.JPEG`.toUpperCase()
  function togglePreprocessStep(step: PreprocessStep) {
    preprocessTouched.current = true
    setPreprocessSteps((current) => toggled(current, step))
  }

  useEffect(() => {
    api.trapperGetConfig()
      .then(setAccount)
      .catch(() => setAccount(null))
  }, [])

  // The resumed session's source folder and scan are restored straight away. Its origin is
  // chosen again once the lists are read (below), and the details typed of its deployment
  // are put back when that deployment is picked (see keepResumedDetails).
  useEffect(() => {
    if (!resumeSession) return
    if (resumeSession.source_dir) setSourceDir(resumeSession.source_dir)
    setImageSource('folder')  // a run that was resumed has its folder
    setScan(resumeSession.scan ?? null)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [resumeSession])

  useEffect(() => {
    if (stepKey !== 'dates' || originOpen < 2 || !sourceDir || guessedFor.current === sourceDir) return
    guessedFor.current = sourceDir
    let cancelled = false
    let finished = false
    setGuessing(true)
    api.guessDetails(sourceDir)
      .then((g) => {
        if (cancelled) return
        finished = true
        setGuess(g)
        // What was already typed stays: only the empty fields are filled in.
        setDeployment((d) => ({
          ...d, start_date: d.start_date || stampTimezone(g.start_date ?? '', timezone), end_date: d.end_date || (g.end_date ? stampTimezone(g.end_date, timezone) : null),
          camera_model: d.camera_model || g.camera_model, camera_id: d.camera_id || g.camera_id,
        }))
      })
      .catch(() => { guessedFor.current = null })
      .finally(() => { if (!cancelled) setGuessing(false) })
    return () => { cancelled = true; if (!finished) guessedFor.current = null; setGuessing(false) }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stepKey, sourceDir, originOpen])

  async function handleBrowse() {
    setBrowsing(true); setBrowseError(null)
    try {
      const { path } = await api.browseFolder()
      if (path) {
        setSourceDir(path); setScan(null); setValidation(null); setValidationError(null)
        await handleScan(path)
      }
    } catch (e) {
      setBrowseError(e instanceof Error ? e.message : 'Could not open the folder browser.')
    } finally {
      setBrowsing(false)
    }
  }

  /** Removes the temporary copy of the memory card, when there is one. */
  function discardCardCopy() {
    const path = cardCopyRef.current
    if (!path) return
    cardCopyRef.current = null; setCardCopy(null)
    void api.discardCardCopy(path).catch(() => {})
  }
  useEffect(() => () => { const path = cardCopyRef.current; if (path) void api.discardCardCopy(path).catch(() => {}) }, [])

  function chooseImageSource(next: 'sd' | 'folder') {
    if (next === imageSource) return
    discardCardCopy()
    setImageSource(next)
    setSourceDir(''); setScan(null); setValidation(null); setValidationError(null); setScanError(null)
    setCardDir(''); setCopyError(null); setCopyProgress(null); setEjected(null)
  }

  /** The card is copied to a temporary folder — it is only read — and, once it is there, the process goes on with the copy as with any local folder. */
  async function copyCard(path: string = cardDir) {
    discardCardCopy()
    setCopying(true); setCopyError(null); setCopyProgress(null); setEjected(null); setScan(null); setValidation(null); setValidationError(null); setSourceDir('')
    try {
      let copy = ''
      await api.copyCard(path, (event) => {
        if (event.type === 'progress') setCopyProgress({ copied: event.copied, files: event.files })
        else if (event.type === 'start') setCopyProgress({ copied: 0, files: event.files })
        else if (event.type === 'done') copy = event.path
      })
      cardCopyRef.current = copy; setCardCopy(copy)
      setSourceDir(copy)
      // The card was only read and it is all on this computer now: it is ejected so it can be taken out.
      try { setEjected(await api.ejectCard(path)) } catch { setEjected({ ejected: false, message: 'Eject the card from the system before taking it out.' }) }
      await handleScan(copy)
    } catch (e) {
      setCopyError(e instanceof Error ? e.message : 'Could not copy the SD card.')
    } finally {
      setCopying(false)
    }
  }

  async function browseCard() {
    setBrowsing(true); setBrowseError(null)
    try {
      const { path } = await api.browseFolder('Select the SD card')
      if (path) { setCardDir(path); await copyCard(path) }
    } catch (e) {
      setBrowseError(e instanceof Error ? e.message : 'Could not open the folder browser.')
    } finally {
      setBrowsing(false)
    }
  }

  async function handleScan(dir: string = sourceDir) {
    setScanning(true); setScanError(null); setScan(null); setValidation(null); setValidationError(null)
    try {
      const result = await api.scanFolder(dir)
      if (resumeSession?.source_dir && dir !== resumeSession.source_dir) { leaveResumedDetails(); detailsKept.current = 'left' }
      setScan(result)
      queue?.onFolder(dir.replace(/[\\/][^\\/]*[\\/]*$/, ''))   // the next deployment of the queue is looked for beside this one
      setGuess(null); guessedFor.current = null  // the details are read from the images when they are asked for
      try {
        const session = await api.saveScan(dir, result, taskId ?? undefined)
        setTaskId(session.task_id)
      } catch {
        // Best-effort — the run still works even if the session can't be saved.
      }
    } catch (e) {
      setScanError(e instanceof Error ? e.message : 'Could not scan the folder.')
    } finally {
      setScanning(false)
    }
  }

  function chooseImageCheckStrictness(check: ImageCheck, strictness: Strictness) {
    setImageChecks((prev) => { const next = new Set(prev); if (strictness === 'skip') next.delete(check); else next.add(check); return next })
    setRequiredImageChecks((prev) => { const next = new Set(prev); if (strictness === 'must') next.add(check); else next.delete(check); return next })
  }

  async function handleValidate() {
    setValidating(true); setValidationError(null); setValidation(null); setCheckProgress(null); setImageCheckStates({})
    try {
      setValidation(await api.validateImages(sourceDir, runnableImageChecks, researchProjectId, deployment.deployment_id || null, setCheckProgress,
        (e) => setImageCheckStates((now) => ({ ...now, [e.check]: e.state }))))
    } catch (e) {
      setValidationError(e instanceof Error ? e.message : 'Could not validate the images.')
    } finally {
      setValidating(false)
    }
  }

  const requiredImageChecksOk = [...requiredImageChecks]
    .filter((c) => checkSettings.VALIDATION[c])
    .every((c) => imageCheckPassed(c, validation) === true)

  const projectErrors = validateResearchProject(projectDraft)
  const shownProjectFieldErrors = shownProjectErrors(projectErrors)
  const selectedProject = localProjects.find((p) => p.acronym === selectedProjectId)
  // the default research project of the settings stands for the project of the page, unless a visit or a saved session brought another one
  const usesDefaultProject = Boolean(defaultProject) && (!selectedProjectId || selectedProjectId.toLowerCase() === defaultProject!.acronym.toLowerCase())
  const selectedLocation = localLocations.find((l) => l.location_id === selectedLocationId)
  /** What has been settled so far, as chips that fill in with each step: the research project, the visit, the photos and the card, and — once the dates and details are
   * set — the deployment, where and when it was, and what the camera and the site are. */
  function progressChips(upTo: 'images' | 'dates' | 'details') {
    const chip = 'rounded-full border border-zinc-300 dark:border-zinc-700 px-3 py-1 text-xs text-zinc-700 dark:text-zinc-300'
    const mono = `${chip} font-mono`
    const day = (iso: string | null | undefined, year: boolean) => (iso ? (year ? formatLocal(iso, timezone) : formatDay(iso, false)) : '…')
    const chips: ReactNode[] = []
    if (selectedProjectId) chips.push(<span key="rp" className={chip}>{selectedProject?.acronym ?? selectedProjectId}</span>)
    if (linkedVisit) chips.push(<span key="visit" className={chip}>Visit <span className="font-mono">{linkedVisit.visit.location_id}</span> · {formatVisitWhen(linkedVisit.visit)} → {formatVisitWhen(linkedVisit.end)}</span>)
    if (upTo !== 'images') {
      if (scan) chips.push(<span key="photos" className={chip}>{scan.image_count.toLocaleString('en-US')} {scan.image_count === 1 ? 'image' : 'images'}</span>)
      if (sdCard) chips.push(<span key="sd" className={chip}>SD card <span className="font-mono">{sdCard}</span></span>)
    }
    if (upTo === 'details') {
      const d = deployment
      const sameYear = d.start_date.slice(0, 4) === (d.end_date ?? '').slice(0, 4)
      if (d.deployment_id) chips.push(<span key="id" className={mono}>{d.deployment_id}</span>)
      if (selectedLocation?.name) chips.push(<span key="loc" className={chip}>{selectedLocation.name}</span>)
      if (d.start_date) chips.push(<span key="dates" className={chip}>{day(d.start_date, !sameYear)} → {day(d.end_date, true)}</span>)
    }
    return chips.length > 0 ? <div className="flex flex-wrap gap-2 mb-6">{chips}</div> : null
  }

  // The deployment needs coordinates (Camtrap DP requires them) — they come with the location.
  const locationLacksCoordinates = Boolean(selectedLocation) && (selectedLocation!.latitude == null || selectedLocation!.longitude == null)
  const originReady = Boolean(selectedProjectId && origin.locationId.trim()) && !locationLacksCoordinates && !addingProject
  const canSaveProject = projectSource !== null && Object.keys(projectErrors).length === 0 && !savingProject
  const accountReady = trapperAccountReady(account)

  async function handleTestConnection() {
    setConn({ status: 'testing', message: '' })
    try {
      const result = await api.trapperTestConnection(NO_CREDENTIALS)
      const { results } = await api.trapperResearchProjects(NO_CREDENTIALS)
      setResearchProjects(results)
      setConn({ status: 'ok', message: `Connected — ${result.research_projects_count} research project(s) available.` })
    } catch (e) {
      setConn({ status: 'error', message: e instanceof Error ? e.message : 'Could not connect to TRAPPER.' })
    }
  }

  // Adding a research project from Trapper connects, with the account of the settings, as soon as it is asked for.
  const wantsTrapper = addingProject && projectSource === 'trapper'
  useEffect(() => {
    if (wantsTrapper && accountReady && conn.status === 'idle') void handleTestConnection()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [wantsTrapper, accountReady, conn.status])

  function resetOriginChoice() {
    setOrigin({ researchProject: '', locationId: '', locationName: '', timezone: '' })
    setSelectedProjectId(''); setAddingProject(false); setProjectSource(null); setProjectDraft(EMPTY_RESEARCH_PROJECT)
    setTrapperProjectPks([])
    setLocalLocations([]); setSelectedLocationId('')
    setClosedVisits(null); setLinkedVisit(null)
    setOriginError(null)
    setDeployment((d) => ({ ...d, location_id: '', location_name: null }))
  }

  /** The location the images were taken at is also the deployment's own. */
  function applyOriginLocation(location?: LocalLocation) {
    const locationId = location?.location_id ?? ''
    setDeployment((d) => ({
      ...d, location_id: locationId || null, location_name: location?.name || null, deployment_id: buildDeploymentId(revision, locationId),
      latitude: location?.latitude ?? null, longitude: location?.longitude ?? null, coordinate_uncertainty: location?.coordinate_uncertainty ?? null,
    }))
  }

  function updateProject<K extends keyof typeof EMPTY_RESEARCH_PROJECT>(key: K, value: (typeof EMPTY_RESEARCH_PROJECT)[K]) {
    setProjectDraft((p) => ({ ...p, [key]: value }))
  }

  /** The revision number, and with it the deployment id. */
  function applyRevision(value: string) {
    setRevision(value)
    setDeployment((d) => ({ ...d, deployment_id: buildDeploymentId(value, d.location_id) }))
  }

  function handleRevisionChange(value: string) {
    revisionTouched.current = true; setRevisionHint(null)
    applyRevision(value)
  }

  // ── Research project ──

  // The cards of the project chosen — and those free for any.
  const projectSdCards = sdCards.filter((c) => (c.research_project ?? '').toLowerCase() === selectedProjectId.toLowerCase())

  function selectProject(project: LocalResearchProject | undefined) {
    setSelectedProjectId(project?.acronym ?? '')
    setSelectedLocationId(''); setOriginError(null); setLinkedVisit(null); setSdCard('')
    setOrigin({ researchProject: project ? `${project.acronym} — ${project.name}` : '', locationId: '', locationName: '', timezone: '' })
    applyOriginLocation(undefined)
  }

  function startAddingProject() {
    setAddingProject(true); setProjectSource(null); setProjectDraft(EMPTY_RESEARCH_PROJECT)
    setTrapperProjectPks([]); setOriginError(null)
  }

  function handleProjectSourceChange(source: OriginSource) {
    setProjectSource(source); setProjectDraft(EMPTY_RESEARCH_PROJECT); setTrapperProjectPks([])
  }

  /** Keeps a research project in the collections folder and picks it. */
  async function addProject(project: LocalResearchProject) {
    setSavingProject(true); setOriginError(null)
    try {
      const saved = await api.saveResearchProject(project)
      setLocalProjects((list) => [...list, saved].sort((a, b) => a.acronym.toLowerCase().localeCompare(b.acronym.toLowerCase())))
      setAddingProject(false)
      selectProject(saved)
    } catch (e) {
      setOriginError(e instanceof Error ? e.message : 'Could not save the research project.')
    } finally {
      setSavingProject(false)
    }
  }

  function handleSaveProject() {
    return addProject({
      ...projectDraft, name: projectDraft.name.trim(), acronym: projectDraft.acronym.trim(),
      event_interval: projectDraft.event_interval ?? 0, trapper_pk: null,
    })
  }

  /** From Trapper: the research projects ticked there are simply added — no form, as many as are ticked.
   * One already kept here is just picked. The first is the one marked by default afterwards. */
  async function handleAddTrapperProjects() {
    setSavingProject(true); setOriginError(null)
    const problems: string[] = []
    const chosen: LocalResearchProject[] = []
    const added: LocalResearchProject[] = []
    for (const pk of trapperProjectPks) {
      const rp = researchProjects.find((p) => String(p.pk) === pk)
      if (!rp) continue
      const already = localProjects.find((p) => p.acronym === rp.acronym)
      if (already) { chosen.push(already); continue }
      const project: LocalResearchProject = { ...EMPTY_RESEARCH_PROJECT, name: rp.name, acronym: rp.acronym ?? '', trapper_pk: rp.pk }
      const problem = validateResearchProject(project)
      if (problem.name || problem.acronym) {
        problems.push(`“${rp.name}” can't be added from TRAPPER as it is: ${problem.acronym ?? problem.name} Add it by hand instead.`)
        continue
      }
      try {
        const saved = await api.saveResearchProject(project)
        added.push(saved); chosen.push(saved)
      } catch (e) {
        problems.push(`“${rp.name}”: ${e instanceof Error ? e.message : 'could not be saved.'}`)
      }
    }
    if (added.length) setLocalProjects((list) => [...list, ...added].sort((a, b) => a.acronym.toLowerCase().localeCompare(b.acronym.toLowerCase())))
    setSavingProject(false)
    if (chosen.length) { setAddingProject(false); selectProject(chosen[0]) }
    if (problems.length) setOriginError(problems.join(' '))
  }

  // ── Location ──

  function selectLocation(location: LocalLocation | undefined) {
    setSelectedLocationId(location?.location_id ?? '')
    setOrigin((o) => ({ ...o, locationId: location?.location_id ?? '', locationName: location?.name ?? '', timezone: location?.timezone ?? '' }))
    applyOriginLocation(location)
    applyTimezone(location?.timezone ?? '')
    setIgnoreDst(location?.ignore_dst ?? null)
  }

  // A resumed session: its research project and then its visit, or its location, are picked again, once they are read, and it goes on to the images.
  const resumedOrigin = resumeSession?.selection?.origin
  const originResumed = useRef(false)
  useEffect(() => {
    if (!resumedOrigin || originResumed.current || selectedProjectId === resumedOrigin.research_project_id) return
    // once the user has picked a project, theirs stands
    if (selectedProjectId) { originResumed.current = true; return }
    const project = localProjects.find((p) => p.acronym === resumedOrigin.research_project_id)
    if (project) selectProject(project)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [resumedOrigin, localProjects, selectedProjectId])
  useEffect(() => {
    if (!resumedOrigin || originResumed.current || selectedProjectId !== resumedOrigin.research_project_id || !closedVisits || localLocations.length === 0) return
    originResumed.current = true
    const location = localLocations.find((l) => l.location_id === resumedOrigin.location_id)
    const visit = resumedOrigin.visit ? closedVisits.find((c) => visitKey(c) === resumedOrigin.visit) : undefined
    // a visit that isn't there any more, or has its deployment now: the origin is chosen by hand
    if (!location || (resumedOrigin.visit && !visit)) return
    if (visit) selectClosedVisit(visit, resumedOrigin.revision)
    else {
      selectLocation(location)
      if (resumedOrigin.revision) { revisionTouched.current = true; applyRevision(resumedOrigin.revision) }
      keepResumedDetails(location, resumedOrigin.revision ?? null)
    }
    setStep(1)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [resumedOrigin, selectedProjectId, closedVisits, localLocations])

  // The origin is kept in the session, as it is chosen or changed.
  const linkedVisitKey = linkedVisit ? visitKey(linkedVisit) : null
  useEffect(() => {
    if (!taskId || !selectedProjectId || !selectedLocationId) return
    api.saveSelection(taskId, {
      destination: 'local', mode: 'new',
      origin: { research_project_id: selectedProjectId, location_id: selectedLocationId, visit: linkedVisitKey, revision: revision || null },
    })?.catch(() => { /* best-effort */ })
  }, [taskId, selectedProjectId, selectedLocationId, linkedVisitKey, revision])

  // Coming from a visit that was just closed: its research project and then the visit are picked, once they are read.
  const closedVisitApplied = useRef(false)
  useEffect(() => {
    if (!closedVisit || closedVisitApplied.current || selectedProjectId === closedVisit.researchProjectId) return
    const project = localProjects.find((p) => p.acronym === closedVisit.researchProjectId)
    if (project) selectProject(project)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [closedVisit, localProjects, selectedProjectId])
  // Coming with only a research project (the visits of a file were just closed): it is picked, and the revision is left to be chosen.
  useEffect(() => {
    if (!researchProject || closedVisit || selectedProjectId === researchProject) return
    const project = localProjects.find((p) => p.acronym === researchProject)
    if (project) selectProject(project)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [researchProject, closedVisit, localProjects])
  useEffect(() => {
    if (!closedVisit || closedVisitApplied.current || selectedProjectId !== closedVisit.researchProjectId || !closedVisits || localLocations.length === 0) return
    const wanted = visitKey({ visit: closedVisit.visit, end: closedVisit.visit })
    const found = closedVisits.find((c) => visitKey(c) === wanted)
    closedVisitApplied.current = true
    // the revision and the visit are given: the origin is done, and it goes on to the images
    if (found) { selectClosedVisit(found); setStep(1) }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [closedVisit, selectedProjectId, closedVisits, localLocations])

  /** What the visit that left the card knows of the camera and the site fills in the details: the camera, who set it up, how it was put up — not the
   * notes, which are of each visit. The visit that collected the card gives only where the period ends: the next deployment starts there. */
  function fillFromVisits(closed: ClosedVisit) {
    setDeployment((d) => fillFromClosedVisit(d, closed))
    setFilledFrom(`the visit ${closed.visit.session}`)
  }

  /** The visit the deployment is of, where its card was left — its location is the deployment's, and its session is the revision. */
  function selectClosedVisit(closed: ClosedVisit | undefined, correctedRevision?: string | null) {
    setOriginError(null)
    if (!closed) { setLinkedVisit(null); selectLocation(undefined); return }
    const location = localLocations.find((l) => l.location_id.toLowerCase() === closed.visit.location_id.toLowerCase())
    if (!location) {
      setOriginError(`The location ${closed.visit.location_id} of that visit is not among those of ${selectedProjectId}.`)
      return
    }
    const revision = correctedRevision || String(revisionOfVisit(closed) || '')
    // before the visit fills anything in: what was typed of another deployment is taken out
    if (!isResumedDeployment(location.location_id, revision || null)) leaveResumedDetails()
    setLinkedVisit(closed)
    selectLocation(location)
    fillFromVisits(closed)
    if (revision) { revisionTouched.current = true; setRevisionHint(null); applyRevision(revision) }
    keepResumedDetails(location, revision || null)
  }

  /** What was typed of a resumed deployment stands over what its visit and its earlier revision say, when it is the same one that is picked: it is taken
   * as entered by hand, so that nothing is merged over it. The location's own fields are as the location says them now. */
  const detailsKept = useRef<'pending' | 'applied' | 'left'>('pending')   // 'left': another folder was scanned, they are not put back any more
  function isResumedDeployment(locationId: string, revision: string | null): boolean {
    const kept = resumeSession?.deployment
    // another project may have a location with the same id
    if (resumedOrigin && resumedOrigin.research_project_id !== selectedProjectId) return false
    return Boolean(kept) && kept!.location_id === locationId && (!revision || kept!.deployment_id === buildDeploymentId(revision, locationId))
  }

  /** The fields of the kept details that are of the deployment, not of its location. */
  function typedOf(kept: DeploymentFields) {
    const { location_id: _l, location_name: _n, latitude: _a, longitude: _o, coordinate_uncertainty: _u, deployment_id: _d, ...typed } = kept
    return typed
  }

  function keepResumedDetails(location: LocalLocation, revision: string | null) {
    const kept = resumeSession?.deployment
    // picked again: what was edited since stands
    if (!kept || detailsKept.current !== 'pending' || !isResumedDeployment(location.location_id, revision)) return
    detailsKept.current = 'applied'
    setDetailsPick('manual')
    sourcePicked.current = true; setDateSource('manual')   // its dates were kept: what is found now does not replace them
    const typed = typedOf(kept), tz = location.timezone ?? ''   // the offset is the one the location has now
    setDeployment((d) => ({ ...d, ...typed, start_date: tz ? stampTimezone(typed.start_date, tz) : typed.start_date, end_date: tz && typed.end_date ? stampTimezone(typed.end_date, tz) : typed.end_date }))
  }

  /** Another deployment is picked, or another folder: what was put back is taken out, and its details come from its own sources again. */
  function leaveResumedDetails() {
    const kept = resumeSession?.deployment
    if (!kept || detailsKept.current !== 'applied') return
    detailsKept.current = 'pending'   // put back when their deployment is picked again
    setDetailsPick(null)
    sourcePicked.current = false; setDateSource(undefined)
    const empty = Object.fromEntries(Object.keys(typedOf(kept)).map((k) => [k, EMPTY_DEPLOYMENT_FIELDS[k as keyof typeof EMPTY_DEPLOYMENT_FIELDS]]))
    setDeployment((d) => ({ ...d, ...empty }))
  }

  /** Sets the timezone and re-stamps both dates with the designator it
   * gives them — the wall-clock time stays, its offset follows. */
  function applyTimezone(tz: string) {
    setTimezone(tz)
    setDeployment((d) => ({
      ...d, start_date: stampTimezone(d.start_date, tz), end_date: d.end_date ? stampTimezone(d.end_date, tz) : d.end_date,
    }))
  }

  function chooseDeploymentCheckStrictness(check: DeploymentCheck, strictness: Strictness) {
    setDeploymentChecks((prev) => { const next = new Set(prev); if (strictness === 'skip') next.delete(check); else next.add(check); return next })
    setRequiredDeploymentChecks((prev) => { const next = new Set(prev); if (strictness === 'must') next.add(check); else next.delete(check); return next })
  }

  useEffect(() => {
    if (!deploymentCheck && !checkingDeployment && !deploymentCheckError) setChecksOpen(1)
  }, [deploymentCheck, checkingDeployment, deploymentCheckError])

  async function handleCheckDeployment() {
    setCheckingDeployment(true); setDeploymentCheckError(null); setDeploymentCheck(null); setDeploymentCheckStates({})
    setAccepted({})   // what was accepted was of the run before
    try {
      setDeploymentCheck(await api.validateDeployment(sourceDir, deployment, runnableDeploymentChecks, {
        // The collection is the one the deployment id names (its R0003 prefix).
        collectionName: null,
        expectedLocationId: origin.locationId || null,
        toleranceHours: Number(toleranceHours),
        researchProjectId: researchProjectId || null,
        statistics: statistics ?? undefined,
        visit: linkedVisit ? {
          left_session: linkedVisit.visit.session, left_sd: linkedVisit.visit.sd ?? null,
          collected_session: linkedVisit.end.session, counted_photos: linkedVisit.end.num_photos ?? null, sd_card: sdCard || null,
          collected_card_status: linkedVisit.end.card_status ?? null, collected_battery_status: linkedVisit.end.battery_status ?? null,
        } : null,
        onCheck: (e) => setDeploymentCheckStates((now) => ({ ...now, [e.check]: e.state })),
      }))
    } catch (e) {
      setDeploymentCheckError(refusedDates(e, deployment) ?? (e instanceof Error ? e.message : 'Could not check the deployment.'))
    } finally {
      setCheckingDeployment(false)
    }
  }

  // The tolerance and what the statistical checks mean by a sequence and by similar come from the settings.
  const toleranceHours = String(checkSettings.POSTVALIDATION.tolerance_hours)
  const statistics = statParamsValid(statParamsOf(checkSettings.POSTVALIDATION))
  const mustPass = [...requiredDeploymentChecks]
    .filter((c) => checkSettings.POSTVALIDATION[c] && shownDeploymentChecks.some((o) => o.value === c))
  const mustFailed = failedChecks(mustPass, deploymentCheck)
  const requiredDeploymentChecksOk = mustPass.every((c) => deploymentCheckPassed(c, deploymentCheck) === true
    || mustFailed.some((f) => f.check === c && isAccepted(accepted, sourceDir, f)))
  /** The deployment as it is prepared and saved: with what was accepted of it in its comments. */
  const deploymentToSave = () => withAccepted(withCaptureMethod(deployment, selectedProject), accepted, sourceDir, mustFailed)

  // Camtrap DP's own rules for the deployment's fields (required ones,
  // ranges, the dates' timezone designator…) — what a new deployment must
  // satisfy to leave the details, and what's flagged under each field.
  const deploymentErrors = validateDeployment(deployment, timezone)
  const fieldErrors = shownErrors(deploymentErrors)
  const revisionNumber = Number(revision)
  const revisionValid = revision.trim() !== '' && Number.isInteger(revisionNumber) && revisionNumber >= 1 && revisionNumber <= 9999
  const deploymentConforms = Object.keys(deploymentErrors).length === 0
  const newDetailsReady = revisionValid && deploymentConforms
  // What names this research project's folder in the local collections folder: its acronym.
  const researchProjectId = selectedProjectId

  // Every collection is kept locally before anything is uploaded: once the
  // deployment is known, work out where its collection goes by default — for the
  // postvalidation's checks and to say so at the import.
  useEffect(() => {
    if (stepKey !== 'checks' && stepKey !== 'prepare') return
    if (!researchProjectId || !deployment.deployment_id) return
    let cancelled = false
    api.collectionPath(researchProjectId, deployment.deployment_id)
      .then((result) => { if (!cancelled) { setPlannedCollection(result); setPlannedCollectionError(null) } })
      .catch((e) => {
        if (cancelled) return
        setPlannedCollection(null)
        setPlannedCollectionError(e instanceof Error ? e.message : 'Could not work out where the collection is kept.')
      })
    return () => { cancelled = true }
  }, [stepKey, researchProjectId, deployment.deployment_id])

  // Whether the deployment the revision and the location name is already kept — said as soon as it can be known.
  useEffect(() => {
    const id = deployment.deployment_id
    if (!inOrigin || !researchProjectId || !id) { setExistingFolder(null); return }
    let cancelled = false
    api.existingDeployments(researchProjectId, [id])
      .then(({ results }) => { if (!cancelled) setExistingFolder(results[id] ?? null) })
      .catch(() => { if (!cancelled) setExistingFolder(null) })
    return () => { cancelled = true }
  }, [inOrigin, researchProjectId, deployment.deployment_id])

  // The revision starts as the next one expected for the location — one after the highest kept — until it is typed.
  useEffect(() => {
    if (!inOrigin || !selectedProjectId || !deployment.location_id || revisionTouched.current) return
    let cancelled = false
    api.nextRevision(selectedProjectId, deployment.location_id)
      .then(({ last, next }) => {
        if (cancelled || revisionTouched.current) return
        applyRevision(String(next))
        setRevisionHint(last
          ? `Filled in as the next after R${String(last).padStart(4, '0')}, the latest kept for this location — change it if it is not right.`
          : 'Filled in as the first revision of this location — change it if it is not right.')
      })
      .catch(() => { /* no suggestion: it is typed */ })
    return () => { cancelled = true }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [inOrigin, selectedProjectId, deployment.location_id])

  // Whether the settings turn Epicollect5 on — read again when they are closed, as they may have changed.
  useEffect(() => {
    if (!inOrigin || settingsOpen) return
    let cancelled = false
    api.getSettings()
      .then((s) => { if (!cancelled) { setEpicollectOn(s.EPICOLLECT5.enabled); setSdCards(s.FIELDWORK?.sd_cards ?? []) } })
      .catch(() => { if (!cancelled) setEpicollectOn(false) })
    return () => { cancelled = true }
  }, [inOrigin, settingsOpen])

  // ...and whether an earlier revision of it was kept, to offer its details.
  useEffect(() => {
    const id = deployment.deployment_id
    // What was filled in from the visits stays said, whatever the id does.
    setFilledFrom(linkedVisit ? `the visit ${linkedVisit.visit.session}` : null)
    if (!inOrigin || !researchProjectId || !id) { setPreviousRevision(null); return }
    let cancelled = false
    api.previousDeployments(researchProjectId, [id])
      .then(({ results }) => { if (!cancelled) setPreviousRevision(results[id] ?? null) })
      .catch(() => { if (!cancelled) setPreviousRevision(null) })
    return () => { cancelled = true }
  }, [inOrigin, researchProjectId, deployment.deployment_id])

  // ...and whether Epicollect5 has the details of this location and revision, to offer them.
  useEffect(() => {
    setEpicollectEntry(null); setEpicollectMissing(null); setEpicollectDone(false); setEpicollectImported(false)
    if (!inOrigin || settingsOpen || !epicollectOn || !deployment.location_id || !revisionValid) return
    let cancelled = false
    void (async () => {
      try {
        const { results } = await api.epicollectEntries(deployment.location_id!, revisionNumber)
        if (cancelled) return
        setEpicollectEntry(results[0] ?? null)  // newest first
        if (results.length === 0) setEpicollectMissing('')
        setEpicollectDone(true)
      } catch (e) {
        if (cancelled) return
        setEpicollectMissing(e instanceof Error ? e.message : 'Could not read the Epicollect5 project.')
        setEpicollectDone(true)
      }
    })()
    return () => { cancelled = true }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [inOrigin, settingsOpen, epicollectOn, deployment.location_id, revisionNumber, revisionValid])

  /** The period each source gives — null when it has none. */
  function periodOf(source: DateSource): Period | null {
    if (source === 'exif') return guess?.start_date ? { start: stampTimezone(guess.start_date, timezone), end: guess.end_date ? stampTimezone(guess.end_date, timezone) : null } : null
    if (source === 'epicollect') return entryPeriod(epicollectEntry?.fields, timezone)
    if (source === 'log') return logEntry?.timestamps ? { start: stampTimezone(logEntry.timestamps.start, timezone), end: stampTimezone(logEntry.timestamps.end, timezone) } : null
    if (source === 'visit' && linkedVisit) {
      const { visit: start, end } = linkedVisit
      return { start: stampTimezone(`${start.date}T${start.time}`, timezone), end: stampTimezone(`${end.date}T${end.time}`, timezone) }
    }
    return null
  }

  function takePeriod(source: DateSource) {
    setDateSource(source)
    const period = periodOf(source)
    if (period) setDeployment((d) => ({ ...d, start_date: period.start ?? '', end_date: period.end }))
  }

  // The period comes from the first source that has it: Epicollect5, the images — and by hand if neither does, once both have been looked at.
  // A better one found later replaces the one taken, unless one was picked.
  useEffect(() => {
    if (stepKey !== 'dates' || sourcePicked.current) return
    const looking = guessing || (epicollectOn && !epicollectDone)
    const best = ([...(linkedVisit ? ['visit'] : []), 'log', 'exif', 'manual'] as DateSource[]).find((src) => (src === 'manual' ? !looking : periodOf(src) !== null))
    if (best && best !== dateSource) takePeriod(best)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stepKey, guess, guessing, epicollectEntry, epicollectOn, epicollectDone, timezone, linkedVisit, logEntry])

  // The collection's logs, read once the deployment has its id: what they say of it is offered as a source.
  const logRead = useRef('')
  useEffect(() => {
    const id = deployment.deployment_id
    if (stepKey !== 'dates' || !selectedProjectId || !id || /-$/.test(id) || logRead.current === `${selectedProjectId}/${id}`) return
    logRead.current = `${selectedProjectId}/${id}`; setLogEntry(null)
    let cancelled = false
    api.logEntry(selectedProjectId, id).then((entry) => { if (!cancelled) setLogEntry(entry.timestamps || entry.fieldwork ? entry : null) }).catch(() => { if (!cancelled) setLogEntry(null) })
    return () => { cancelled = true }
  }, [stepKey, selectedProjectId, deployment.deployment_id])

  function pickSource(source: DateSource) {
    sourcePicked.current = true
    takePeriod(source)
  }

  /** Fills the camera, site and notes from the entry of Epicollect5 — the dates follow the source picked. */
  function fillFromEpicollect(entry: EpicollectEntry) {
    setEpicollectImported(true); setEpicollectMissing(null)
    setDeployment((d) => ({ ...applyEntry(d, entry.fields, timezone), start_date: d.start_date, end_date: d.end_date }))
    setFilledFrom(`the Epicollect5 entry “${entryLabel(entry)}”`)
    setDetailsPick('manual')
    setEpicollectMessage({ kind: 'info', text: `Filled in from “${entryLabel(entry)}” — check the camera, site and notes in More details.` })
  }

  // The research projects kept in the collections folder — read each time the origin step is shown.
  useEffect(() => {
    if (stepKey !== 'origin') return
    let cancelled = false
    listWorking(resumeSession?.selection?.origin?.research_project_id)
      .then(async ({ results }) => {
        if (cancelled) return
        setLocalProjects(results)
        // With none picked (and no visit to take it from), the default research project of the general settings comes filled in — once.
        if (selectedProjectId || closedVisit || researchProject || resumeSession || defaultProjectApplied.current) return
        defaultProjectApplied.current = true
        const wanted = await defaultResearchProject()
        const found = wanted ? results.find((p) => p.acronym.toLowerCase() === wanted.toLowerCase()) : undefined
        if (found && !cancelled) selectProject(found)
      })
      .catch((e) => { if (!cancelled) setOriginError(e instanceof Error ? e.message : 'Could not read the collections folder.') })
    return () => { cancelled = true }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stepKey])

  // ...and the locations of the one picked.
  useEffect(() => {
    if (!selectedProjectId) { setLocalLocations([]); return }
    let cancelled = false
    api.listLocalLocations(selectedProjectId)
      .then(({ results }) => { if (!cancelled) setLocalLocations(results.filter(inTheApp)) })
      .catch((e) => { if (!cancelled) setOriginError(e instanceof Error ? e.message : 'Could not read the locations.') })
    return () => { cancelled = true }
  }, [selectedProjectId])

  // ...and its visits that closed a deployment with none yet: the deployment is of one of them, and its location is the visit's. When there are
  // none (or they can't be read) the location is asked for as it always was.
  useEffect(() => {
    setClosedVisits(null)
    if (!selectedProjectId) return
    let cancelled = false
    Promise.resolve().then(() => api.closedVisits(selectedProjectId))
      .then(({ results }) => { if (!cancelled) setClosedVisits(results) })
      .catch(() => { if (!cancelled) setClosedVisits([]) })
    return () => { cancelled = true }
  }, [selectedProjectId])

  const canImport = Boolean(plannedCollection) && Boolean(researchProjectId) && deploymentConforms

  function handleBack() {
    setStep((s) => s - 1)
  }

  /** Saves the deployment's own fields (best-effort) before moving on to
   * the postvalidation. */
  async function handleContinueFromDeployment() {
    setSavingDetails(true)
    if (taskId) {
      try { await api.saveDetails(taskId, deployment) } catch { /* best-effort */ }
    }
    setSavingDetails(false)
    setDeploymentCheck(null)   // the details may have changed: the checks are run on them again
    setStep((s) => s + 1)
  }

  // The dates and details come after the images: they open at their first part (the origin was the step before).
  useEffect(() => {
    if (stepKey !== 'dates') return
    setOriginOpen((n) => Math.max(n, 2)); setOriginReached((n) => Math.max(n, 2))
  }, [stepKey])

  // Going back to change anything before the preprocessing makes what it did stale: it is run again (the pending folder is simply redone).
  useEffect(() => {
    if (STEPS[step].key !== 'prepare') { setPreprocessed(null); setPreprocessEvents([]) }
  }, [step])

  function preprocessOptions(): PreprocessingOptions {
    return {
      rename: effectivePreprocessSteps.has('rename'), resize: effectivePreprocessSteps.has('resize'), resize_width: preSettings.resize_width,
      metadata: effectivePreprocessSteps.has('metadata'), owner: preSettings.owner, publisher: preSettings.publisher,
      coverage: preSettings.coverage, license_url: preSettings.license_url, research_project: selectedProject?.name ?? '',
      convert_to_utc: preSettings.convert_to_utc,
    }
  }

  useEffect(() => { if (preprocessed?.type !== 'done') setResultsDone(false) }, [preprocessed])

  /** Back to choosing the steps: what was prepared is put aside, to prepare again. */
  function handleEditPreprocessSteps() {
    setPreprocessed(null); setPreprocessEvents([]); setPreprocessError(null)
  }

  async function handlePreprocess() {
    setPreprocessing(true); setPreprocessEvents([]); setPreprocessError(null); setPreprocessed(null); setMetadataTiming(null)
    try {
      // Into its collection in the collections folder (a new one is named like the deployment's R0003 prefix) — still pending: not sealed.
      await api.preprocess(
        sourceDir, plannedCollection!.path, plannedCollection!.exists ? null : plannedCollection!.collection, deploymentToSave(), preprocessOptions(),
        (event) => {
          setPreprocessEvents((prev) => withEvent(prev, event))
          if (event.type === 'done') setPreprocessed(event)
          if (event.type === 'metadata') {
            const now = Date.now(), done = event.index ?? 0
            setMetadataTiming((t) => (t && done > 0 ? { ...t, at: now, done } : { start: now, at: now, done, total: event.total }))
          }
        },
      )
    } catch (e) {
      setPreprocessError(e instanceof Error ? e.message : 'The preprocessing failed.')
    } finally {
      setPreprocessing(false)
    }
  }

  async function handleImport() {
    setImporting(true); setEvents([]); setImportError(null); setDestDir(null); setCopied(false)
    try {
      await api.consolidate(sourceDir, plannedCollection!.path, deploymentToSave(), (event) => {
        setEvents((prev) => withEvent(prev, event))
        if (event.type === 'done') {
          setDestDir(event.dest_dir)
          // The visit that closed it now has its deployment.
          if (linkedVisit && selectedProjectId) api.linkVisit(selectedProjectId, linkedVisit.visit, deployment.deployment_id).catch(() => {})
          // The run finished — nothing left to resume.
          if (taskId) api.discardSession(taskId).catch(() => {})
        }
      })
    } catch (e) {
      setImportError(e instanceof Error ? e.message : 'The import failed.')
    } finally {
      setImporting(false)
    }
  }

  const [openFolderError, setOpenFolderError] = useState<string | null>(null)
  async function handleOpenFolder() {
    setOpenFolderError(null)
    try { await api.openFolder(destDir!) } catch (e) { setOpenFolderError(e instanceof Error ? e.message : String(e)) }
  }

  function handleStartOver() {
    detailsKept.current = 'left'; setDetailsPick(null)
    setSavedOpen(false); setStep(0); setImagesOpen(1); setImagesReached(1); setOriginOpen(1); setOriginReached(1)
    setSourceDir(''); setScan(null); setScanError(null); setValidation(null); setValidationError(null)
    setGuess(null); guessedFor.current = null; sourcePicked.current = false; setDateSource(undefined)
    const start = startingChecks(checkSettings)   // as the settings say, again; read again when the images are reached
    setImageChecks(start.image); setRequiredImageChecks(start.requiredImage); checksStarted.current = false
    resetOriginChoice()
    setConn({ status: 'idle', message: '' })
    setResearchProjects([])
    setDeployment(EMPTY_DEPLOYMENT_FIELDS); setTimezone('')
    setPlannedCollection(null); setPlannedCollectionError(null)
    setDeploymentCheck(null); setDeploymentCheckError(null)
    preprocessTouched.current = false
    setRevision(''); revisionTouched.current = false; setRevisionHint(null)
    setDeploymentChecks(start.deployment); setRequiredDeploymentChecks(start.requiredDeployment)
    setSdCard('')
    setEvents([]); setImportError(null); setDestDir(null); setCopied(false)
    setPreprocessEvents([]); setPreprocessError(null); setPreprocessed(null)
    setTaskId(null)
  }

  /** Takes back what was copied from the previous revision: the optional details start empty again. */
  // The sources to pick the details from are shown when there are two to choose from, by hand included.
  // The details are what the previous deployment says, overwritten with what the visit says, and locked until Edit details.
  const pickable = Boolean(linkedVisit || previousRevision)
  const detailsSource: 'merge' | 'manual' = detailsPick === 'manual' ? 'manual' : pickable ? 'merge' : 'manual'
  const visitSays = linkedVisit && visitApplies(linkedVisit.visit) ? linkedVisit : null
  const visitFound = detailsFound(visitSays ? fillFromClosedVisit(EMPTY_DEPLOYMENT_FIELDS, visitSays) : EMPTY_DEPLOYMENT_FIELDS)
  const previousFound = detailsFound(previousRevision ? fillFromPreviousRevision(EMPTY_DEPLOYMENT_FIELDS, previousRevision.deployment) : EMPTY_DEPLOYMENT_FIELDS)
  useEffect(() => {
    if (detailsSource !== 'merge') return
    setDeployment((d) => mergedDetails(d, previousRevision?.deployment ?? null, linkedVisit))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [detailsSource, linkedVisit, previousRevision])

  function handleStartEmpty() {
    setDeployment((d) => ({ ...d, ...Object.fromEntries(FILLED_FROM_PREVIOUS.map((k) => [k, EMPTY_DEPLOYMENT_FIELDS[k]])) }))
    setFilledFrom(null)
  }

  function updateField<K extends keyof DeploymentFields>(key: K, value: DeploymentFields[K]) {
    setDeployment((d) => ({ ...d, [key]: value }))
  }

  const connectionForm = <TrapperAccountNotice account={account} conn={conn} onRetry={handleTestConnection} />

  return (
    <>
    {fixingDates && (
      <TimeFixPage initial={{ folder: sourceDir, researchProjectId: selectedProjectId, visit: linkedVisit?.visit }} onBack={() => { setFixingDates(false); setAccepted({}) }} onOpenSettings={onOpenSettings} settingsOpen={settingsOpen} parent="Import the images" />
    )}
    <div className={fixingDates ? 'hidden' : PAGE_CLASS}>
      {/* not while hidden: its path in the header would not come back with it */}
      {!fixingDates && (
        <PageHeader icon={MENU_ICONS.deployment} title="Import the images" description="Organizes a folder of camera-trap images into its revision."
          parent="Menu" onParent={onBack} />
      )}

      {queue && (
        // which deployment of the queue is being imported: big, with how far the queue has gone, and kept at the top while the page scrolls
        <div role="status" aria-label="The deployment in the queue" className="sticky top-0 z-20 mb-6 overflow-hidden rounded-xl border-2 border-blue-400 dark:border-blue-700 bg-blue-50 dark:bg-zinc-900 text-blue-900 dark:text-blue-100 shadow-md">
          <div className="flex flex-wrap items-center gap-x-6 gap-y-3 px-5 py-4">
            <div className="min-w-0">
              <p className="text-xs font-semibold uppercase tracking-wide text-blue-700 dark:text-blue-300">Deployment {queue.index + 1} of {queue.total}</p>
              <p className="font-mono text-2xl font-bold text-zinc-900 dark:text-zinc-50 break-all">{queue.current}</p>
            </div>
            {!destDir && (
              <span className="ml-auto flex items-center gap-2">
                <button type="button" className={btnOutline} disabled={importing || preprocessing} onClick={queue.onSkip}>Skip this one</button>
                <button type="button" className={btnOutline} disabled={importing || preprocessing} onClick={queue.onStop}>Stop here</button>
              </span>
            )}
          </div>
          <div role="progressbar" aria-label="Deployments of the queue" aria-valuemin={0} aria-valuemax={queue.total} aria-valuenow={queue.index} className="h-1.5 bg-blue-100 dark:bg-blue-950">
            <div className="h-full bg-blue-500 transition-[width] duration-500" style={{ width: `${(queue.index / Math.max(queue.total, 1)) * 100}%` }} />
          </div>
        </div>
      )}

      {/* Step indicator */}
      <div className="flex items-start mb-10">
        {STEPS.map((s, i) => (
          <div key={s.key} className="relative flex-1 flex flex-col items-center">
            {i < STEPS.length - 1 && (
              <div aria-hidden="true" className={`absolute top-[18px] left-[calc(50%+26px)] w-[calc(100%-52px)] border-t ${i < step ? 'border-emerald-500' : 'border-zinc-300 dark:border-zinc-700'}`} />
            )}
            <div
              className={`relative w-9 h-9 rounded-full flex items-center justify-center font-bold mb-1 text-sm ${
                i < step ? 'bg-emerald-600 text-white' : i === step ? 'bg-blue-600 text-white' : 'bg-zinc-200 dark:bg-zinc-700 text-zinc-500 dark:text-zinc-400'
              }`}
            >
              {i < step ? <BadgeIcon className="h-4 w-4" /> : i + 1}
            </div>
            <small className={`text-xs text-center ${i === step ? 'text-zinc-900 dark:text-zinc-100' : 'text-zinc-500 dark:text-zinc-400'}`}>
              {s.label}
            </small>
          </div>
        ))}
      </div>

      {/* ── Step: the images — their folder, the checks, the results ── */}
      {stepKey === 'images' && (() => {
        const folderName = sourceDir.split(/[\\/]/).filter(Boolean).pop() ?? sourceDir
        const imageCount = scan ? `${scan.image_count.toLocaleString('en-US')} ${scan.image_count === 1 ? 'image' : 'images'}` : ''
        const mustCount = shownImageChecks.filter((o) => imageChecks.has(o.value) && requiredImageChecks.has(o.value)).length
        const imagesUnlocked = (n: number) => (n === 1 ? true : n === 2 ? Boolean(scan) : Boolean(validation || validating || validationError))
        const imagesStatus = (n: number): 'open' | 'done' | 'locked' | 'running' | 'error' => {
          if (n === 3 && n === imagesOpen) return validating ? 'running' : validationError ? 'error' : 'open'
          return n === imagesOpen ? 'open' : n <= imagesReached && imagesUnlocked(n) ? 'done' : 'locked'
        }
        const runChecks = () => { openImagesStep(3); handleValidate() }
        return (
        <div>
          {closedVisit && (
            <Notice kind="info" className="mb-4">
              The images of the visit <strong>{closedVisit.visit.session}</strong> to <strong>{closedVisit.visit.location_id}</strong> ({closedVisit.researchProjectId}), whose card was collected: its research project and its visit are chosen for you.
            </Notice>
          )}
          {progressChips('images')}
          <StepHeading>Images</StepHeading>
          <p className="text-sm text-zinc-500 dark:text-zinc-400 mb-4">
            Select a folder with the camera-trap images, choose which checks to run, and validate the images before they go any further.
          </p>
          <div className="border-t border-zinc-200 dark:border-zinc-700" />
          <WizardStep n={1} title="Select the folder" status={imagesStatus(1)} canEdit={!validating} onEdit={() => setImagesOpen(1)}
                      description="Where the deployment's camera-trap images are, on this computer."
                      summary={scan && <>{folderName}<br />{imageCount}{sdCard && <> · SD card <span className="font-mono">{sdCard}</span></>}</>}>
            {selectedProjectId && (
              <div className="mb-4"><FormCard title="Which SD card is it?" description={`The label written on the card the images come from — one of ${selectedProjectId}'s, or one with no project.`}>
                <Notice kind="info" className="mb-3">
                  {linkedVisit?.visit.sd
                    ? <span>Choose the one whose label you read on the card. It is checked against the card the visit <strong>{linkedVisit.visit.session}</strong> to <strong>{linkedVisit.visit.location_id}</strong> says was left in the camera, so that the card and the field notes are seen to agree.</span>
                    : <span>Choose the one whose label you read on the card. It is checked against the card the visit says was left in the camera.</span>}
                </Notice>
                <SdCardsTable cards={projectSdCards} selected={sdCard} onSelect={setSdCard}
                  empty={projectSdCards.length === 0 ? `No SD cards for ${selectedProjectId} in the settings yet.` : 'No SD card matches.'} />
              </FormCard></div>
            )}
            <fieldset className="mb-4">
              <legend className={labelClass}>Are the images on an SD card?</legend>
              <ChoiceCards<'sd' | 'folder'> label="Are the images on an SD card?" value={imageSource} onChange={chooseImageSource}
                choices={[
                  { value: 'sd', label: 'Yes, they are on the SD card', description: 'The card is only read: its content is copied to a temporary folder', icon: <><path d="M6 3h8l4 4v14H6z" /><path d="M9 7v3M12 7v3M15 7v3" /></> },
                  { value: 'folder', label: 'No, they are in a folder', description: 'Already copied to this computer', icon: <path d="M3 7a2 2 0 012-2h4l2 2h8a2 2 0 012 2v8a2 2 0 01-2 2H5a2 2 0 01-2-2z" /> },
                ]} />
            </fieldset>
            {imageSource === 'sd' && (
              <div className="mb-4 reveal">
                <label className={labelClass} htmlFor="card-dir">Where is the SD card?</label>
                <div className="flex gap-2">
                  <input id="card-dir" className={`${inputClass} flex-1`} placeholder="/run/media/me/CARD" value={cardDir} disabled={copying}
                         onChange={(e) => { setCardDir(e.target.value); setCopyError(null) }} onKeyDown={(e) => { if (e.key === 'Enter' && cardDir.trim() && !copying) void copyCard() }} />
                  <button type="button" className={`${btnOutline} flex items-center gap-2`} disabled={browsing || copying} onClick={() => void browseCard()}>
                    {browsing && <SmallSpinner />}
                    {browsing ? 'Browsing…' : 'Browse…'}
                  </button>
                  <button type="button" className={btnPrimary} disabled={!cardDir.trim() || copying} onClick={() => void copyCard()}>Copy the card</button>
                </div>
                {browseError && <p className="text-sm text-red-600 dark:text-red-400 mt-2">{browseError}</p>}
                {copying && (
                  <div role="status" className="mt-3 flex items-center gap-3 rounded border border-zinc-300 dark:border-zinc-700 px-4 py-3 text-sm text-zinc-600 dark:text-zinc-400">
                    <SmallSpinner />
                    {copyProgress && copyProgress.files > 0 ? `Copying the card to a temporary folder… ${copyProgress.copied.toLocaleString('en-US')} of ${copyProgress.files.toLocaleString('en-US')} files` : 'Reading the card…'}
                  </div>
                )}
                {copyError && <p role="alert" className="text-sm text-red-600 dark:text-red-400 mt-2">{copyError}</p>}
                {cardCopy && !copying && <p className={`${hintClass} mt-2`}>Copied to a temporary folder, which is removed when the import is over. The card itself was not changed.{ejected && ` ${ejected.message}`}</p>}
              </div>
            )}
            {imageSource === 'folder' && (
            <div className="mb-4">
              <label className={labelClass} htmlFor="source-dir">Folder</label>
              <div className="flex gap-2">
                <input id="source-dir" className={`${inputClass} flex-1`} placeholder="/home/me/Pictures/R0001-SITE_01"
                       value={sourceDir} onChange={(e) => { setSourceDir(e.target.value); setScan(null); setValidation(null); setValidationError(null) }} />
                <button type="button" className={`${btnOutline} flex items-center gap-2`} disabled={browsing} onClick={handleBrowse}>
                  {browsing && <SmallSpinner />}
                  {browsing ? 'Browsing…' : 'Browse…'}
                </button>
              </div>
              {browseError && <p className="text-sm text-red-600 dark:text-red-400 mt-2">{browseError}</p>}
              {queue?.parentFolder && !sourceDir.trim() && !scanning && (
                <p className={`${hintClass} mt-2`}>
                  Beside the one before:{' '}
                  <button type="button" className="font-mono underline text-blue-700 dark:text-blue-300" onClick={() => { const dir = `${queue.parentFolder}/${queue.current}`; setSourceDir(dir); void handleScan(dir) }}>{`${queue.parentFolder}/${queue.current}`}</button>
                </p>
              )}
            </div>
            )}
            {scanError && <p className="text-sm text-red-600 dark:text-red-400 mb-3">{scanError}</p>}
            {scanning ? (
              <div className="flex items-center gap-3 rounded border border-zinc-300 dark:border-zinc-700 px-4 py-3 text-sm text-zinc-600 dark:text-zinc-400">
                <SmallSpinner /> Scanning the folder…
              </div>
            ) : scan ? (
              <div className={`flex items-center gap-3 rounded border px-4 py-3 ${
                scan.image_count > 0
                  ? 'border-emerald-300 dark:border-emerald-800 bg-emerald-50 dark:bg-emerald-950/40'
                  : 'border-amber-300 dark:border-amber-700 bg-amber-50 dark:bg-amber-950/40'
              }`}>
                <div aria-hidden="true" className={`w-8 h-8 shrink-0 rounded-full flex items-center justify-center text-white font-bold ${scan.image_count > 0 ? 'bg-emerald-600' : 'bg-amber-600'}`}>
                  <BadgeIcon kind={scan.image_count > 0 ? 'tick' : 'alert'} className="h-4 w-4" />
                </div>
                <div className="flex-1 min-w-0 text-sm">
                  <p className="font-semibold text-zinc-900 dark:text-zinc-100">
                    {scan.image_count > 0 ? `${imageCount} found` : 'No images found'}
                  </p>
                  <p className="text-zinc-600 dark:text-zinc-400">
                    {scan.file_count.toLocaleString('en-US')} {scan.file_count === 1 ? 'file' : 'files'} in the folder
                    {scan.file_count > 0 && ` · ${scan.image_count === scan.file_count ? 'every file is an image' : `${(scan.file_count - scan.image_count).toLocaleString('en-US')} not ${scan.file_count - scan.image_count === 1 ? 'an image' : 'images'}`}`}
                  </p>
                  {scan.warnings.map((w, i) => <p key={i} className="text-amber-700 dark:text-amber-400">{w}</p>)}
                </div>
                <button type="button" className={btnOutline} onClick={() => handleScan()}>Scan again</button>
              </div>
            ) : sourceDir ? (
              <button type="button" className={btnOutline} onClick={() => handleScan()}>Scan</button>
            ) : null}
            <div className="flex justify-end items-center mt-4">
              <button type="button" aria-label="Continue to the checks" className={btnPrimary} disabled={!scan || scanning} onClick={() => openImagesStep(2)}>Continue<span aria-hidden="true"> →</span></button>
            </div>
          </WizardStep>

          <WizardStep n={2} title="Choose the checks" status={imagesStatus(2)} canEdit={!validating} onEdit={() => setImagesOpen(2)}
                      description="Choose which checks to run over the images, and how strict each one should be."
                      summary={<>{runnableImageChecks.length} {runnableImageChecks.length === 1 ? 'check' : 'checks'} to run{mustCount > 0 && ` · ${mustCount} must pass`}</>}>
            {shownImageChecks.length === 0 ? (
              <p className="text-sm text-zinc-500 dark:text-zinc-400 mb-2">
                Every validation check is turned off in the settings, so there is nothing to run here — go on.
              </p>
            ) : (
              <>
                <StrictnessTable options={shownImageChecks} enabled={imageChecks} required={requiredImageChecks} running={false}
                                 describe={(c) => IMAGE_CHECK_DESCRIPTIONS[c]} outcome={() => undefined} onChoose={chooseImageCheckStrictness} />
                <p className="text-xs text-zinc-500 dark:text-zinc-400 mb-2">
                  <strong className="font-semibold text-zinc-700 dark:text-zinc-300">Skip</strong> doesn't run the check · <strong className="font-semibold text-zinc-700 dark:text-zinc-300">Warn</strong> shows the problems but lets you continue · <strong className="font-semibold text-zinc-700 dark:text-zinc-300">Must pass</strong> blocks you until it passes.
                </p>
              </>
            )}
            <div className="flex items-center justify-between gap-3 mt-4">
              <button type="button" className={btnOutline} onClick={() => setImagesOpen(1)}><span aria-hidden="true">← </span>Back</button>
              <button type="button" className={`${btnPrimary} flex items-center gap-2`} disabled={runnableImageChecks.length === 0 || validating} onClick={runChecks}>
                <svg aria-hidden="true" viewBox="0 0 24 24" className="h-3.5 w-3.5 fill-current"><path d="M6 4l14 8-14 8z" /></svg>Run checks
              </button>
            </div>
          </WizardStep>

          <WizardStep n={3} title="Results" status={imagesStatus(3)} canEdit={!validating} onEdit={() => setImagesOpen(3)}
                      description={imagesReport && !validating
                        ? <>How each check went, and the images that failed them.<br />Last run {formatRun(imagesReport.created_at)}</>
                        : 'How each check went, and the images that failed them.'}
                      summary={validation && (requiredImageChecksOk ? 'Checks run — you can continue' : 'A check set to Must pass failed')}
                      badge={validating ? describeImageCheckProgress(checkProgress) : undefined} expanded={imagesOpen === 3}
                      action={validation && imagesOpen === 3 ? (
                        <div className="flex gap-2">
                          {imagesReport && !validating && <a className={`${btnOutline} flex items-center gap-2`} href={api.reportUrl(imagesReport.id, 'csv')} download><DownloadIcon />Download report</a>}
                          <button type="button" className={`${btnOutline} flex items-center gap-2`} disabled={validating || runnableImageChecks.length === 0} onClick={handleValidate}>
                            {validating ? <SmallSpinner /> : <RunAgainIcon />}{validating ? 'Checking…' : 'Run again'}
                          </button>
                        </div>
                      ) : undefined}>
            <ValidationDashboard
              variant="steps" rows required={new Set([...requiredImageChecks].filter((c) => imageChecks.has(c)))} onReport={setImagesReport} runLabel="Run again" runningLabel="Checking…" title={folderName} subtitle={imageCount}
              reportId={validation?.report_id ?? null} running={validating} canRun={runnableImageChecks.length > 0} onRun={handleValidate}
            >
              {({ report, openCheck, open, filters, onFilters }) => {
                const problems = report ? shownImageChecks.filter((o) => (report.checks[o.value]?.failed ?? 0) > 0) : []
                const blocking = problems.filter((o) => requiredImageChecks.has(o.value) && imageChecks.has(o.value))
                const issueImages = report?.totals.images_with_issues ?? 0
                const plural = (n: number, one: string, many: string) => `${n.toLocaleString('en-US')} ${n === 1 ? one : many}`
                return (
                  <>
                    {/* how many passed and failed is in the figures above: only what stops the import is said */}
                    {report && blocking.length > 0 && (
                      <Notice role="status" className="mb-4" kind="error">
                        {plural(blocking.length, 'check', 'checks')} set to Must pass found problems in {plural(issueImages, 'image', 'images')} — {blocking.map((o) => o.label).join(', ')}: resolve {blocking.length === 1 ? 'it' : 'them'} to continue.
                      </Notice>
                    )}
                    {report ? (
                      <CheckResultsTable report={report} options={shownImageChecks} enabled={imageChecks} required={requiredImageChecks} describe={(c) => IMAGE_CHECK_DESCRIPTIONS[c]} filters={filters} onFilters={onFilters} />
                    ) : (
                      <>
                        {validating && <ChecksProgress checks={shownImageChecks.map((o) => o.value).filter((c) => runnableImageChecks.includes(c))} states={imageCheckStates}
                                                       detail={checkProgress ? describeImageCheckProgress(checkProgress) : undefined} />}
                        <StrictnessTable options={shownImageChecks} enabled={imageChecks} required={requiredImageChecks} running={validating} states={imageCheckStates} results
                                         describe={(c) => IMAGE_CHECK_DESCRIPTIONS[c]}
                                         outcome={() => undefined}
                                         opened={openCheck as ImageCheck | null} onOpen={open} />
                      </>
                    )}
                  </>
                )
              }}
            </ValidationDashboard>
            {validationError && <p className="text-sm text-red-600 dark:text-red-400 mt-2">{validationError}</p>}
            {/* The report says it all; the plain lines are only for when it couldn't be written. */}
            {validation && !validation.report_id && <ValidationReport validation={validation} />}
          </WizardStep>
        </div>
        )
      })()}

      {/* ── Step: where and when the images were taken ── */}
      {(stepKey === 'origin' || stepKey === 'dates') && (() => {
        // The origin is the first step; the dates and the details are the third, whose own two parts are the 2nd and the 3rd.
        const part = stepKey === 'origin' ? 1 : Math.max(originOpen, 2)
        const whenOpen = part === 2 && originReady
        const moreOpen = part === 3 && originReady
        const originStatus = (n: number): 'open' | 'done' | 'locked' => {
          if (n === 1) return !whenOpen && !moreOpen ? 'open' : 'done'
          if (n === 2) return whenOpen ? 'open' : originReady && originReached >= 2 ? 'done' : 'locked'
          return moreOpen ? 'open' : originReady && originReached >= 3 ? 'done' : 'locked'
        }
        const moreFilled = [deployment.camera_id, deployment.camera_model, deployment.camera_height, deployment.camera_depth, deployment.camera_tilt, deployment.camera_heading, deployment.camera_interval,
          deployment.detection_distance, deployment.feature_type, deployment.habitat, deployment.setup_by, deployment.bait_use, deployment.timestamp_issues, deployment.deployment_groups, deployment.comments,
          deployment.tags.length || null].filter((v) => v != null && v !== '' && v !== false).length
        return (
        <div>
          {stepKey === 'dates' && progressChips('dates')}

          <StepHeading>{stepKey === 'origin' ? 'Origin' : 'Dates and details'}</StepHeading>
          <p className="text-sm text-zinc-500 dark:text-zinc-400 mb-4">
            {stepKey === 'origin'
              ? 'Say where the images were taken: the research project and the visit they come from.'
              : 'Say when the images were collected, then add what you know about the camera and the site — the rest can wait.'}
          </p>
          <div className="border-t border-zinc-200 dark:border-zinc-700" />
          {stepKey === 'origin' && (
          <WizardStep n={1} title={closedVisits && closedVisits.length > 0 ? 'When was it collected?' : 'Where was it taken?'} status={originStatus(1)} canEdit onEdit={() => setOriginOpen(1)}
                      description={closedVisits && closedVisits.length > 0
                        ? (usesDefaultProject && !addingProject
                          ? <>Tell us in which of the visits of the project{' '}
                              {onOpenSettings
                                ? <LinkButton className="font-mono font-bold text-zinc-800 dark:text-zinc-100" title="See the details of the research project in the settings" onClick={() => onOpenSettings('projects', undefined, defaultProject!.acronym)}>{defaultProject!.acronym}</LinkButton>
                                : <strong className="font-mono font-bold text-zinc-800 dark:text-zinc-100">{defaultProject!.acronym}</strong>}{' '}
                              the SD card that holds the images you want to link to the new deployment was installed.</>
                          : 'Pick the research project, then tell us in which of its visits the SD card that holds the images you want to link to the new deployment was installed.')
                        : `The research project and the location the images come from. They are kept in ${APP_NAME} — pick one that is already there, or add a new one, by hand or from TRAPPER.`}
                      summary={selectedProject && selectedLocation && <>
                        {selectedProject.acronym} · {selectedLocation.location_id}{selectedLocation.name ? `, ${selectedLocation.name}` : ''}<br />
                        {linkedVisit && <>Collected visit: {visitLabel(linkedVisit)}<br /></>}
                        {selectedLocation.latitude != null && selectedLocation.longitude != null && <>GPS {selectedLocation.latitude}, {selectedLocation.longitude} · </>}Timezone {timezone || 'unknown'}
                      </>}>
          {usesDefaultProject && !addingProject ? null : (
          <FormCard title="Research project" description="Those found in the collections folder.">
            {!addingProject ? (
              <>
                <label className="sr-only" htmlFor="origin-research-project">Research project</label>
                <Combobox
                  id="origin-research-project" options={localProjects.map((p) => ({ value: p.acronym, label: `${p.acronym} — ${p.name}` }))}
                  value={selectedProjectId} onChange={(id) => selectProject(localProjects.find((p) => p.acronym === id))}
                  placeholder={localProjects.length === 0 ? 'No research projects yet' : 'Select a research project…'}
                  clearLabel="Clear research project"
                />
                {localProjects.length === 0 && <p className={hintClass}>The collections folder has no research projects yet — add the first one.</p>}
                <div className="mt-3">
                  <button type="button" className={btnOutline} onClick={startAddingProject}>➕ Add a new research project</button>
                </div>
              </>
            ) : (
              <div>
                <p className="text-sm font-semibold text-zinc-800 dark:text-zinc-200 mb-3">New research project</p>
                <OptionCards options={ORIGIN_SOURCE_OPTIONS} selected={projectSource} onChoose={handleProjectSourceChange} />

                {projectSource === 'trapper' && (
                  <div className="mt-4">
                    {conn.status !== 'ok' ? connectionForm : (
                      <>
                        <p className={labelClass}>TRAPPER research projects</p>
                        <CheckboxList
                          filterLabel="Filter TRAPPER research projects" emptyText="No research projects found in TRAPPER." disabled={savingProject}
                          options={researchProjects.map((p) => ({ value: String(p.pk), label: p.acronym ? `${p.acronym} — ${p.name}` : p.name }))}
                          selected={trapperProjectPks} onChange={setTrapperProjectPks}
                        />
                        <p className={hintClass}>Tick one or more — they are added to the collections folder as they are, and the first one is picked.</p>
                      </>
                    )}
                  </div>
                )}

                {projectSource === 'manual' && (
                  <div className="grid grid-cols-2 gap-4 mt-4">
                    <div className="col-span-2">
                      <Field label="Name" required maxLength={RESEARCH_PROJECT_LIMITS.name} value={projectDraft.name} error={shownProjectFieldErrors.name}
                             onChange={(v) => updateProject('name', v)} />
                    </div>
                    <Field label="Acronym" required maxLength={RESEARCH_PROJECT_LIMITS.acronymMax} placeholder="e.g. DONA" value={projectDraft.acronym}
                           hint={`Between ${RESEARCH_PROJECT_LIMITS.acronymMin} and ${RESEARCH_PROJECT_LIMITS.acronymMax} characters. It names the project's folder.`} error={shownProjectFieldErrors.acronym}
                           onChange={(v) => updateProject('acronym', v)} />
                    <Field label="Event interval" type="number" required min={0} step={1} value={projectDraft.event_interval?.toString() ?? ''}
                           error={shownProjectFieldErrors.event_interval} onChange={(v) => updateProject('event_interval', v ? Number(v) : null)} />
                    <SelectField label="Sampling design" allowEmpty={false} options={SAMPLING_DESIGN_OPTIONS} value={String(projectDraft.sampling_design)}
                                 onChange={(v) => updateProject('sampling_design', Number(v))} />
                    <SelectField label="Sensor method" allowEmpty={false} options={SENSOR_METHOD_OPTIONS} value={String(projectDraft.sensor_method)}
                                 onChange={(v) => updateProject('sensor_method', Number(v))} />
                    <SelectField label="Animal types" allowEmpty={false} options={ANIMAL_TYPES_OPTIONS} value={String(projectDraft.animal_types)}
                                 onChange={(v) => updateProject('animal_types', Number(v))} />
                    <SelectField label="Bait use" allowEmpty={false} options={BAIT_USE_OPTIONS} value={String(projectDraft.bait_use)}
                                 onChange={(v) => updateProject('bait_use', Number(v))} />
                    <div className="col-span-2">
                      <Field label="Keywords" hint="Comma or space delimited tags." value={projectDraft.keywords} onChange={(v) => updateProject('keywords', v)} />
                    </div>
                    <div className="col-span-2">
                      <TextAreaField label="Abstract" maxLength={RESEARCH_PROJECT_LIMITS.text} value={projectDraft.abstract} error={shownProjectFieldErrors.abstract}
                                     onChange={(v) => updateProject('abstract', v)} />
                    </div>
                    <div className="col-span-2">
                      <TextAreaField label="Methods" maxLength={RESEARCH_PROJECT_LIMITS.text} value={projectDraft.methods} error={shownProjectFieldErrors.methods}
                                     onChange={(v) => updateProject('methods', v)} />
                    </div>
                    <div className="col-span-2">
                      <TextAreaField label="Description" maxLength={RESEARCH_PROJECT_LIMITS.text} value={projectDraft.description} error={shownProjectFieldErrors.description}
                                     onChange={(v) => updateProject('description', v)} />
                    </div>
                  </div>
                )}

                <div className="flex items-center gap-3 mt-4">
                  {projectSource === 'manual' && (
                    <button type="button" className={`${btnPrimary} flex items-center gap-2`} disabled={!canSaveProject} onClick={handleSaveProject}>
                      {savingProject && <SmallSpinner />}
                      Save research project
                    </button>
                  )}
                  {projectSource === 'trapper' && conn.status === 'ok' && (
                    <button type="button" className={`${btnPrimary} flex items-center gap-2`} disabled={trapperProjectPks.length === 0 || savingProject} onClick={handleAddTrapperProjects}>
                      {savingProject && <SmallSpinner />}
                      {`Add ${trapperProjectPks.length} research project${trapperProjectPks.length === 1 ? '' : 's'}`}
                    </button>
                  )}
                  <button type="button" className={btnOutline} onClick={() => { setAddingProject(false); setOriginError(null) }}>Cancel</button>
                </div>
              </div>
            )}
          </FormCard>
          )}

          {selectedProjectId && !addingProject && closedVisits !== null && closedVisits.length > 0 && (
            <>
            <FormCard title="Revision" description="Select the revision that the visit in which the SD card was installed belongs to.">
              <RevisionSquares all={{ label: 'All revisions', note: `${closedVisits.length} ${closedVisits.length === 1 ? 'visit' : 'visits'} without deployment`, strong: String(closedVisits.length) }} variablesInBold value={revisionPick === null ? '' : String(revisionPick)}
                revisions={[...new Set(closedVisits.map((c) => revisionOfVisit(c)).filter((r): r is number => r !== null))].sort((x, y) => y - x).map((r) => { const n = closedVisits.filter((c) => revisionOfVisit(c) === r).length; return { id: String(r), label: `R${String(r).padStart(4, '0')}`, note: `${n} ${n === 1 ? 'visit' : 'visits'} without deployment`, strong: String(n) } })}
                onPick={(id) => { const r = id ? Number(id) : null; setRevisionPick(r); if (r !== null && linkedVisit && revisionOfVisit(linkedVisit) !== r) selectClosedVisit(undefined) }} />
            </FormCard>
            <FormCard title="Collected visit" description="Select the visit in which the SD card was installed. Only the visits whose SD cards have already been collected are shown.">
              <ClosedVisitsTable
                researchProject={selectedProjectId} visits={closedVisits.filter((c) => revisionPick === null || revisionOfVisit(c) === revisionPick)}
                selectedKey={linkedVisit ? visitKey(linkedVisit) : ''} onSelect={selectClosedVisit}
                locations={localLocations} onOpenSite={onOpenSettings ? (id) => onOpenSettings('locations', selectedProjectId, id) : undefined}
                sdCards={projectSdCards} onOpenSdCard={onOpenSettings ? (label) => onOpenSettings('sdcards', selectedProjectId, label) : undefined}
                filters={[{ label: `Revision: ${revisionPick === null ? 'All' : `R${String(revisionPick).padStart(4, '0')}`}`, tone: 'blue' }]} total={closedVisits.length}
              />
              {linkedVisit && locationLacksCoordinates && (
                <p className="text-xs text-amber-600 dark:text-amber-400 mt-2">{selectedLocationId} has no coordinates, and a deployment needs them — add them to the location.</p>
              )}
            </FormCard>
            </>
          )}

          {selectedProjectId && !addingProject && closedVisits !== null && closedVisits.length === 0 && (
            <Notice kind="warning" role="status" className="!items-start"
                    action={onRegisterVisits && <button type="button" className={btnPrimary} onClick={() => onRegisterVisits(selectedProjectId)}>Register the visits</button>}>
              <strong>There is no collected visit without a deployment in {selectedProjectId}.</strong> A deployment is always linked to a visit — the one that left the camera, closed by the one that collected its
              card —: its dates, its SD card and the images counted on it are the visit's. Register the visits first, by hand or from a file with their history.
            </Notice>
          )}

          {originError && <p className="text-sm text-red-600 dark:text-red-400 mt-2">{originError}</p>}
            <div className="flex justify-between items-center mt-4">
              {onBack ? <button type="button" className={btnOutline} onClick={onBack}><span aria-hidden="true">← </span>Back</button> : <div />}
              <button type="button" aria-label="Continue to the images" className={btnPrimary} disabled={!originReady} onClick={() => setStep((n) => n + 1)}>Continue<span aria-hidden="true"> →</span></button>
            </div>
          </WizardStep>
          )}

          {stepKey === 'dates' && (
          <WizardStep n={2} title={closedVisits && closedVisits.length > 0 ? 'Dates of the deployment' : 'When was it collected?'} status={originStatus(2)} canEdit onEdit={() => setOriginOpen(2)}
                      description={!timezone
                        ? <span className="text-red-600 dark:text-red-400">The location <strong>{deployment.location_id}</strong> has no timezone, and a deployment needs it: add it to the location.</span>
                        : <>Tell us when the images of <strong>{deployment.location_id}</strong> were collected. Times are in <strong>{timezone}</strong>, which {ignoreDst ? 'has no daylight saving time' : 'follows daylight saving time'}.</>}
                      summary={deployment.start_date && <>{deployment.deployment_id}<br />{formatLocal(deployment.start_date, timezone)} → {deployment.end_date ? formatLocal(deployment.end_date, timezone) : '…'}</>}>
            {guessing && <p role="status" className="text-sm text-zinc-500 dark:text-zinc-400 mb-3">Reading the dates and the camera from the images…</p>}
              {/* With a visit chosen the revision, and so the id of the deployment, are the visit's: nothing is asked, and the card is only there for what has to be said */}
              {(!linkedVisit || (epicollectEntry && !epicollectImported) || (epicollectDone && epicollectMissing !== null && !epicollectMessage) || epicollectMessage || existingFolder || fieldErrors.deployment_id) && (
              <FormCard title={linkedVisit ? undefined : 'Which revision is this?'}>
                {!linkedVisit && <div className="flex items-end gap-6 flex-wrap">
                  <div>
                    <div className="flex items-baseline gap-3 mb-1.5">
                      <label className="text-sm font-semibold text-zinc-700 dark:text-zinc-300" htmlFor="field-revision">Revision</label>
                      <span className="text-xs text-red-600 dark:text-red-400">Required</span>
                    </div>
                    <div className="inline-flex items-stretch rounded-lg border border-zinc-300 dark:border-zinc-600 overflow-hidden bg-zinc-100 dark:bg-zinc-800">
                      <button type="button" aria-label="Lower the revision number" disabled={!revisionValid || Number(revision) <= 1}
                              className="w-12 text-lg text-zinc-700 dark:text-zinc-300 hover:bg-zinc-200 dark:hover:bg-zinc-700 disabled:opacity-40"
                              onClick={() => handleRevisionChange(String(Number(revision) - 1))}>−</button>
                      <input id="field-revision" type="number" min={1} max={9999} step={1} placeholder="e.g. 3" value={revision}
                             onChange={(e) => handleRevisionChange(e.target.value)}
                             className="w-20 text-center bg-white dark:bg-zinc-900 text-zinc-900 dark:text-zinc-100 font-mono focus:outline-none [appearance:textfield] [&::-webkit-inner-spin-button]:appearance-none [&::-webkit-outer-spin-button]:appearance-none" />
                      <button type="button" aria-label="Raise the revision number" disabled={revisionValid && Number(revision) >= 9999}
                              className="w-12 text-lg text-zinc-700 dark:text-zinc-300 hover:bg-zinc-200 dark:hover:bg-zinc-700 disabled:opacity-40"
                              onClick={() => handleRevisionChange(String((revisionValid ? Number(revision) : 0) + 1))}>+</button>
                    </div>
                  </div>
                  <div>
                    <label className="block text-sm text-zinc-500 dark:text-zinc-400 mb-1.5" htmlFor="field-deployment-id">Deployment Id</label>
                    <input id="field-deployment-id" readOnly value={deployment.deployment_id} placeholder="Filled in from the revision"
                           className="rounded-full border border-zinc-300 dark:border-zinc-700 bg-zinc-100 dark:bg-zinc-800 px-4 py-2 font-mono text-sm text-zinc-800 dark:text-zinc-200 w-64 max-w-full" />
                  </div>
                </div>}
                {revision.trim() !== '' && !revisionValid && <p className="text-xs text-red-600 dark:text-red-400 mt-2">Must be a whole number between 1 and 9999.</p>}
                {fieldErrors.deployment_id && <p className="text-xs text-red-600 dark:text-red-400 mt-2">{fieldErrors.deployment_id}</p>}
                {!linkedVisit && <p className={hintClass}>{`1 for the first visit to this location, 2 for the second, and so on.${revisionHint ? ` ${revisionHint}` : ''}`}</p>}
                {epicollectEntry && !epicollectImported && (
                  <div className="mt-4 flex items-center gap-4 flex-wrap rounded-xl border border-blue-200 dark:border-blue-900 bg-blue-50 dark:bg-blue-950/50 px-5 py-4 text-sm text-blue-900 dark:text-blue-100">
                    <svg aria-hidden="true" viewBox="0 0 24 24" className="h-5 w-5 shrink-0 fill-none stroke-current text-blue-600 dark:text-blue-300" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="9" /><path d="M12 11v5M12 8h.01" /></svg>
                    <span className="flex-1 min-w-[14rem]">
                      Epicollect5 has an entry for <strong>{deployment.location_id}</strong>, revision {revisionNumber}.
                      The camera, site and notes can be filled in from it.
                    </span>
                    <button type="button" className="rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-blue-700" onClick={() => fillFromEpicollect(epicollectEntry)}>Import from Epicollect5</button>
                  </div>
                )}
                {epicollectDone && epicollectMissing !== null && !epicollectMessage && (
                  <div role="alert" className="mt-4 flex items-center gap-4 flex-wrap rounded-xl border border-amber-200 dark:border-amber-900 bg-amber-50 dark:bg-amber-950/50 px-5 py-4 text-sm text-amber-900 dark:text-amber-100">
                    <svg aria-hidden="true" viewBox="0 0 24 24" className="h-5 w-5 shrink-0 fill-none stroke-current text-amber-600 dark:text-amber-300" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M12 3 2 20h20L12 3z" /><path d="M12 10v4M12 17h.01" /></svg>
                    <span className="flex-1 min-w-[14rem]">
                      {epicollectMissing || <>Epicollect5 has no entry for <strong>{deployment.location_id}</strong>, revision {revisionNumber}: its details have to be filled in here.</>}
                    </span>
                    {onOpenSettings && <button type="button" className="rounded-lg bg-amber-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-amber-700" onClick={() => onOpenSettings('epicollect')}>Open Epicollect5 settings</button>}
                  </div>
                )}
                {epicollectMessage && (
                  <p role={epicollectMessage.kind === 'error' ? 'alert' : 'status'}
                     className={`mt-3 text-sm ${epicollectMessage.kind === 'error' ? 'text-red-600 dark:text-red-400' : 'text-blue-800 dark:text-blue-300'}`}>{epicollectMessage.text}</p>
                )}
                {existingFolder && (
                  <Notice kind="warning" role="alert" className="mt-3">
                    This deployment already exists: <span className="font-mono break-all">{existingFolder}</span> is already kept, and importing again
                    would be refused as it would mix them. Choose another revision or location, or move that folder away.
                  </Notice>
                )}
              </FormCard>
              )}

              <RecordingPeriod
                visits={linkedVisit ? { left: linkedVisit.visit.session, collected: linkedVisit.end.session } : null} fromVisits={dateSource === 'visit'}
                start={deployment.start_date || null} end={deployment.end_date ?? null} timezone={timezone}
                onEdit={() => pickSource('manual')} onRestore={() => pickSource('visit')}
                editForm={<DeploymentFormBody collapsible periodOnly deployment={deployment} timezone={timezone} errors={fieldErrors} onField={updateField} datesGuessed={false} />} />
              <div className="flex justify-between items-center mt-4">
                <button type="button" className={btnOutline} onClick={handleBack}><span aria-hidden="true">← </span>Back</button>
                <button type="button" aria-label="Continue to more details" className={btnPrimary} disabled={!newDetailsReady} onClick={() => { setOriginOpen(3); setOriginReached(3) }}>Continue<span aria-hidden="true"> →</span></button>
              </div>
          </WizardStep>

          )}

          {stepKey === 'dates' && (
          <WizardStep n={3} title="More details" status={originStatus(3)} canEdit onEdit={() => { setOriginOpen(3); setOriginReached(3) }}
                      description="Everything here is optional. Fill in what you know now — you can add the rest later. These are the fields the deployment is published with: the deployments.csv of its Camtrap DP package, what TRAPPER keeps of it. What is left empty is empty there."
                      summary={moreFilled > 0 ? `${moreFilled} ${moreFilled === 1 ? 'detail' : 'details'} filled in` : 'Nothing filled in yet'}>
            {pickable && (
              <PrefilledDetails
                previous={previousRevision ? { id: previousRevision.deployment_id, fields: previousFound.count } : null}
                visit={visitSays ? { session: visitSays.visit.session, when: formatVisitWhen(visitSays.visit), fields: visitFound.count } : null}
                locked={detailsSource === 'merge'} onEdit={() => setDetailsPick('manual')} onRestore={() => setDetailsPick(null)} />
            )}
            {filledFrom && !pickable && (
              <div className="mb-4 flex items-center gap-3 rounded-xl border border-emerald-300 dark:border-emerald-900 bg-emerald-50 dark:bg-emerald-950/40 px-5 py-4 text-sm text-emerald-900 dark:text-emerald-100">
                <svg aria-hidden="true" viewBox="0 0 24 24" className="h-5 w-5 shrink-0 fill-none stroke-current" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><rect x="9" y="9" width="11" height="11" rx="2" /><path d="M5 15V6a2 2 0 0 1 2-2h9" /></svg>
                <span className="flex-1"><strong className="font-semibold">Filled in from {filledFrom}.</strong> Change anything that&rsquo;s different this time.{linkedVisit && filledFrom?.startsWith('the visit') && <> What you change stays in the deployment: the visits (the field sheet) are not changed.</>}</span>
                <button type="button" className="rounded-lg border border-emerald-400 dark:border-emerald-800 px-4 py-2 text-sm font-medium hover:bg-emerald-100 dark:hover:bg-emerald-900/40" onClick={handleStartEmpty}>Start empty</button>
              </div>
            )}
            <LockedDetailsContext.Provider value={pickable && detailsSource === 'merge'}>
              <DetailsFromContext.Provider value={[visitSays && `Visit ${visitSays.visit.session}`, previousRevision?.deployment_id].filter(Boolean).join(' & ') || null}>
                <MoreDetailsForm deployment={deployment} errors={fieldErrors} onField={updateField} askCaptureMethod={asksCaptureMethod(selectedProject)} />
              </DetailsFromContext.Provider>
            </LockedDetailsContext.Provider>
          </WizardStep>
          )}
        </div>
        )
      })()}

      {/* ── Step: check the details ── */}
      {stepKey === 'checks' && (() => {
        const imageCount = scan ? `${scan.image_count.toLocaleString('en-US')} ${scan.image_count === 1 ? 'image' : 'images'}` : ''
        return (
        <div>
          {progressChips('details')}

          <StepHeading>Check the details</StepHeading>
          <p className="text-sm text-zinc-500 dark:text-zinc-400 mb-4">
            Now that we know when and where the images were taken, we check the deployment's names and dates, and that the images fit it.
            Choose how strict each check should be.
          </p>
          <div className="border-t border-zinc-200 dark:border-zinc-700" />

          <WizardStep n={1} title="Choose the checks" status={checksOpen === 1 ? 'open' : 'done'} canEdit={!checkingDeployment} onEdit={() => setChecksOpen(1)}
                      description="Choose how strict each check should be: skip it, warn about what it finds, or make it a must."
                      summary={<>{runnableDeploymentChecks.length} {runnableDeploymentChecks.length === 1 ? 'check' : 'checks'} to run{requiredDeploymentChecks.size > 0 && ` · ${requiredDeploymentChecks.size} must pass`}</>}>
            {shownDeploymentChecks.length === 0 ? (
              <p className="text-sm text-zinc-500 dark:text-zinc-400 mb-2">
                Every postvalidation check is turned off in the settings, so there is nothing to run here — go on.
              </p>
            ) : (
              <>
                <StrictnessTable
                  options={shownDeploymentChecks.map((o) => ({ value: o.value, label: DEPLOYMENT_CHECK_DISPLAY[o.value].label }))}
                  enabled={deploymentChecks} required={requiredDeploymentChecks} running={false}
                  describe={(c) => DEPLOYMENT_CHECK_DISPLAY[c].description(deployment.location_id ?? '').replace(/\.$/, '')}
                  outcome={() => undefined} onChoose={chooseDeploymentCheckStrictness} />
                <p className="text-xs text-zinc-500 dark:text-zinc-400 mb-2">
                  <strong className="font-semibold text-zinc-700 dark:text-zinc-300">Skip</strong> doesn't run the check · <strong className="font-semibold text-zinc-700 dark:text-zinc-300">Warn</strong> shows the problems but lets you continue · <strong className="font-semibold text-zinc-700 dark:text-zinc-300">Must pass</strong> blocks you until it passes.
                </p>
                <div className="flex justify-end mt-4">
                  <button type="button" className={`${btnPrimary} flex items-center gap-2`} disabled={runnableDeploymentChecks.length === 0 || checkingDeployment}
                          onClick={() => { setChecksOpen(2); void handleCheckDeployment() }}>
                    <svg aria-hidden="true" viewBox="0 0 24 24" className="h-3.5 w-3.5 fill-current"><path d="M6 4l14 8-14 8z" /></svg>Run checks
                  </button>
                </div>
              </>
            )}
          </WizardStep>

          <WizardStep n={2} title="Check results" status={checkingDeployment ? 'running' : deploymentCheckError ? 'error' : deploymentCheck ? (checksOpen === 2 ? 'open' : 'done') : 'locked'}
                      canEdit={!checkingDeployment} onEdit={() => setChecksOpen(2)} expanded={checksOpen === 2}
                      description={deploymentCheckReport && !checkingDeployment
                        ? <>How each check went.<br />{imageCount} · last run {formatRun(deploymentCheckReport.created_at)}</>
                        : 'How each check went.'}
                      summary={deploymentCheck && (requiredDeploymentChecksOk ? 'Checks run — you can continue' : 'A check set to Must pass failed')}
                      badge={checkingDeployment ? 'Checking…' : undefined}
                      action={deploymentCheck && checksOpen === 2 ? (
                        <div className="flex gap-2">
                          {deploymentCheckReport && !checkingDeployment && <a className={`${btnOutline} flex items-center gap-2`} href={api.reportUrl(deploymentCheckReport.id, 'csv')} download><DownloadIcon />Download report</a>}
                          <button type="button" className={`${btnOutline} flex items-center gap-2`} disabled={checkingDeployment || runnableDeploymentChecks.length === 0} onClick={() => void handleCheckDeployment()}>
                            {checkingDeployment ? <SmallSpinner /> : <RunAgainIcon />}{checkingDeployment ? 'Checking…' : 'Run again'}
                          </button>
                        </div>
                      ) : undefined}>
            {shownDeploymentChecks.length > 0 && (
              <ValidationDashboard
                variant="steps" rows required={new Set([...requiredDeploymentChecks].filter((c) => deploymentChecks.has(c)))} onReport={setDeploymentCheckReport} title={deployment.deployment_id} subtitle={imageCount}
                reportId={deploymentCheck?.report_id ?? null} running={checkingDeployment} canRun={runnableDeploymentChecks.length > 0}
                onRun={handleCheckDeployment} runLabel="Run again" runningLabel="Checking…"
              >
                {({ report, openCheck, open, filters, onFilters }) => {
                  const problems = report ? shownDeploymentChecks.filter((o) => (report.checks[o.value]?.failed ?? 0) > 0) : []
                  const blocking = problems.filter((o) => requiredDeploymentChecks.has(o.value) && deploymentChecks.has(o.value)
                    && !mustFailed.some((f) => f.check === o.value && isAccepted(accepted, sourceDir, f)))
                  const plural = (n: number, one: string, many: string) => `${n.toLocaleString('en-US')} ${n === 1 ? one : many}`
                  const fixes = deploymentCheck ? deploymentFixes(deploymentCheck, deployment, {
                    cameraState: cameraFix, fixDates: () => setFixingDates(true),
                    keepCamera: async (label, make, model) => { setCameraFix('keeping'); try { await keepCamera(label, make, model); setCameraFix('kept') } catch (e) { setCameraFix(e instanceof Error ? e.message : 'The camera could not be updated.') } },
                  }) : []
                  return (
                    <>
                      {/* how many passed and failed is in the figures above: what is said is what stops the import, and what can be put right here */}
                      {((report && blocking.length > 0) || fixes.length > 0) && (
                        <Notice role="status" className="mb-4" kind={blocking.length > 0 ? 'error' : 'warning'}
                          action={fixes.length > 0 ? <FixesBadge count={fixes.length} open={fixesOpen} onToggle={() => setFixesOpen(!fixesOpen)} /> : undefined}>
                          {blocking.length > 0
                            ? <>{plural(blocking.length, 'check', 'checks')} set to Must pass found problems — {blocking.map((o) => DEPLOYMENT_CHECK_DISPLAY[o.value].label).join(', ')}: resolve {blocking.length === 1 ? 'it' : 'them'} to continue.</>
                            : <>Some of the problems the checks found can be put right here. {mustFailed.length > 0
                                ? (requiredDeploymentChecksOk ? 'The ones set to Must pass have been accepted, so you can continue.' : 'Resolve or accept the ones set to Must pass to continue.')
                                : 'None is set to Must pass, so you can continue.'}</>}
                        </Notice>
                      )}
                      <AvailableFixes fixes={fixes} open={fixesOpen} />
                      {deploymentCheck?.report_id && <div className="mb-4"><CameraComparison result={deploymentCheck} withOffer={false} /></div>}
                      {report ? (
                        <CheckResultsTable report={report} options={shownDeploymentChecks.map((o) => ({ value: o.value, label: DEPLOYMENT_CHECK_DISPLAY[o.value].label }))}
                          enabled={deploymentChecks} required={requiredDeploymentChecks}
                          describe={(c) => DEPLOYMENT_CHECK_DISPLAY[c].description(deployment.location_id ?? '').replace(/\.$/, '')} filters={filters} onFilters={onFilters} />
                      ) : (
                        <>
                        {checkingDeployment && (() => {
                          const order = shownDeploymentChecks.map((o) => o.value).filter((c) => runnableDeploymentChecks.includes(c))
                          const now = order.find((c) => deploymentCheckStates[c] === 'running')
                          return <ChecksProgress checks={order} states={deploymentCheckStates} detail={now ? `${DEPLOYMENT_CHECK_DISPLAY[now].label}…` : undefined} />
                        })()}
                        <StrictnessTable states={deploymentCheckStates}
                          options={shownDeploymentChecks.map((o) => ({ value: o.value, label: DEPLOYMENT_CHECK_DISPLAY[o.value].label }))}
                          enabled={deploymentChecks} required={requiredDeploymentChecks} running={checkingDeployment} results
                          describe={(c) => DEPLOYMENT_CHECK_DISPLAY[c].description(deployment.location_id ?? '').replace(/\.$/, '')}
                          outcome={() => undefined}
                          opened={openCheck as DeploymentCheck | null} onOpen={open} />
                        </>
                      )}
                    </>
                  )
                }}
              </ValidationDashboard>
            )}
            {deploymentCheckError && <p className="text-sm text-red-600 dark:text-red-400 mt-2">{deploymentCheckError}</p>}
            {deploymentCheck && !deploymentCheck.report_id && <DeploymentCheckReport result={deploymentCheck} toleranceHours={toleranceHours} onKeepCamera={keepCamera} />}
            {!checkingDeployment && <AcceptFailedChecks deployments={[{ folder: sourceDir, id: deployment.deployment_id, failures: mustFailed }]} accepted={accepted} onChange={setAccepted} />}
            {deploymentCheck?.report_id && deploymentCheck.stopped_early && <Notice kind="info" className="mt-3" role="status">{stoppedEarlyText(deploymentCheck.stopped_early)}</Notice>}
          </WizardStep>
        </div>
        )
      })()}

      {/* ── Step: prepare the images and save the deployment ── */}
      {stepKey === 'prepare' && (() => {
        const rows: PreprocessRow[] = [
          { key: 'copy', label: 'Copy into the collection', always: true, text: <>Copies every image into the deployment&rsquo;s folder. Anything that isn&rsquo;t an image is copied as it is.</> },
          { key: 'dates', label: 'Read the capture dates', always: true, text: timezone && isUtcZone(timezone)
            ? <>The cameras keep UTC: the dates are read as they are. They give the day in the name of each image and its date in the metadata. The dates in the images are never changed. An image with no date of its own uses its file&rsquo;s date.</>
            : <>Read from each image as the clock of the camera in <span className="font-mono">{timezone || 'the timezone of the details'}</span>{ignoreDst ? ', ignoring summer time' : ''}{preSettings.convert_to_utc ? ', converted to UTC' : ''}. They give the day in the name of each image and its date in the metadata. The dates in the images are never changed. An image with no date of its own uses its file&rsquo;s date.</> },
          { key: 'rename', label: 'Rename the images', step: 'rename', text: <><span className="font-mono">{'<deployment>__<YYYYMMDD>_<n>.<EXT>'}</span> in upper case — for example <span className="font-mono">{exampleImageName}</span>.</> },
          { key: 'resize', label: 'Resize the images', step: 'resize', text: <>Images wider than <strong>{preSettings.resize_width} px</strong> are resized to that width, keeping their proportions, EXIF and colour profile.</> },
          { key: 'metadata', label: 'Add metadata', step: 'metadata', text: <>Authorship, rights and license, written into each image as XMP.</>, disabledReason: exiftool === false ? 'ExifTool is not installed, and writing the metadata needs it.' : undefined },
        ]
        const doneRun = preprocessed?.type === 'done'
        const active = (r: (typeof rows)[number]) => r.always || (r.step !== undefined && effectivePreprocessSteps.has(r.step))
        // The images go through copy, dates, rename and resize in one pass, then the metadata is written: the pass's steps share its progress out between them.
        const activeRows = rows.filter(active)
        const passRows = activeRows.filter((r) => r.key !== 'metadata')
        const lastCopy = [...preprocessEvents].reverse().find((e) => e.type === 'copy')
        const writingMetadata = preprocessEvents.some((e) => e.type === 'metadata' || e.type === 'sealing')
        const currentStep = writingMetadata && activeRows.length > passRows.length
          ? activeRows.length - 1
          : lastCopy && lastCopy.type === 'copy' && lastCopy.total > 0 ? Math.min(passRows.length - 1, Math.floor((lastCopy.index / lastCopy.total) * passRows.length)) : 0
        const stepStatus = (r: (typeof rows)[number]): 'done' | 'running' | 'pending' => {
          if (doneRun) return 'done'
          const at = activeRows.indexOf(r)
          return !preprocessing ? 'pending' : at < currentStep ? 'done' : at === currentStep ? 'running' : 'pending'
        }
        const prepStarted = preprocessing || doneRun || Boolean(preprocessError)
        const prepStatus2 = importing ? 'running' : importError ? 'error' : destDir ? 'done' : resultsDone ? 'open' : 'locked'
        return (
          <div>
            {progressChips('details')}

            <StepHeading>Prepare and save</StepHeading>
            <p className="text-sm text-zinc-500 dark:text-zinc-400 mb-4">
              Choose what is done to the images, see how it went, and save the deployment in your local collection.
            </p>
            <div className="border-t border-zinc-200 dark:border-zinc-700" />

            <WizardStep n={1} title="Processing steps" status={destDir ? 'locked' : prepStarted ? 'done' : 'open'} canEdit={!preprocessing} onEdit={handleEditPreprocessSteps}
                        summary={`${activeRows.length} ${activeRows.length === 1 ? 'step' : 'steps'} chosen`}
                        description={destDir ? 'Locked: the deployment is saved and sealed.' : "Choose what to do to the images. They're copied, renamed, resized and tagged into the deployment's folder. Your originals are never touched, and nothing is final until you save."}>
              <PreprocessStepsTable rows={rows} active={active} disabled={preprocessing} onToggle={togglePreprocessStep} />
              {effectivePreprocessSteps.has('metadata') && (
                <WrittenMetadata settings={preSettings} projectName={selectedProject?.name ?? ''} onOpenSettings={onOpenSettings && (() => onOpenSettings())}
                                 coverage={deployment.location_name || deployment.location_id || 'the deployment’s location'} />
              )}
              {plannedCollectionError && <p className="text-sm text-red-600 dark:text-red-400 mb-4">{plannedCollectionError}</p>}
              <div className="flex justify-end">
                <button type="button" className={`${btnPrimary} flex items-center gap-2`} disabled={!plannedCollection || preprocessing} onClick={handlePreprocess}><svg aria-hidden="true" viewBox="0 0 24 24" className="h-3.5 w-3.5 fill-current"><path d="M6 4l14 8-14 8z" /></svg>Start preparing</button>
              </div>
            </WizardStep>

            <WizardStep n={2} title="Processing results" status={destDir ? 'locked' : preprocessing ? 'running' : preprocessError ? 'error' : doneRun ? 'done' : 'locked'} canEdit={resultsDone && !importing && !destDir} onEdit={() => setResultsDone(false)} expanded={doneRun && !resultsDone} badge={preprocessing ? 'Preparing…' : undefined}
                        action={!preprocessing && !destDir && !resultsDone && (doneRun || preprocessError) ? (
                          <div className="flex gap-2">
                            {preprocessed?.type === 'done' && preprocessed.report_id && <a className={`${btnOutline} flex items-center gap-2`} href={api.reportUrl(preprocessed.report_id, 'csv')} download><DownloadIcon />Download report</a>}
                            <button type="button" className={`${btnOutline} flex items-center gap-2`} disabled={importing} onClick={handlePreprocess}><RunAgainIcon />Prepare again</button>
                          </div>
                        ) : undefined}
                        summary={preprocessed?.type === 'done' ? `${(preprocessed.processed ?? 0).toLocaleString('en-US')} ${preprocessed.processed === 1 ? 'image' : 'images'} prepared${preprocessed.skipped ? `, ${preprocessed.skipped} skipped` : ''}` : undefined}
                        description={destDir ? 'Locked: the deployment is saved and sealed.' : 'How each step went, and which images, if any, had to be skipped.'}>
              {preprocessing && (
                <div className="mb-4" role="status" aria-label={`Step ${currentStep + 1} of ${activeRows.length}`}>
                  <div className="flex items-baseline justify-between text-sm">
                    <span className="font-semibold text-zinc-900 dark:text-zinc-100">Step {currentStep + 1} of {activeRows.length}</span>
                    <span className="text-zinc-500 dark:text-zinc-400">{Math.round((currentStep / activeRows.length) * 100)}%</span>
                  </div>
                  <div className="mt-2 h-2 rounded-full bg-zinc-200 dark:bg-zinc-700 overflow-hidden">
                    <div className="h-full rounded-full bg-blue-600 transition-all" style={{ width: `${(currentStep / activeRows.length) * 100}%` }} />
                  </div>
                </div>
              )}
              <ValidationDashboard
                variant="steps" preprocessing lastRunLine
                title="Processing" subtitle={scan ? `${scan.image_count.toLocaleString('en-US')} ${scan.image_count === 1 ? 'image' : 'images'}` : ''}
                reportId={preprocessed?.type === 'done' ? preprocessed.report_id ?? null : null}
                running={preprocessing} canRun={Boolean(plannedCollection) && !preprocessing} onRun={handlePreprocess} runLabel="Start preparing" runningLabel="Preparing…"
              >
                {({ report, openCheck, open }) => (
                  <div className="overflow-x-auto rounded-lg border border-zinc-200 dark:border-zinc-700 mb-4">
                    <table className="w-full text-sm">
                      <thead className="bg-zinc-50 dark:bg-zinc-800">
                        <tr className="text-xs font-medium text-zinc-500 dark:text-zinc-400">
                          <th scope="col" className="px-4 py-2.5 text-left">Step</th>
                          <th scope="col" className="px-4 py-2.5 text-right">Status</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-zinc-200 dark:divide-zinc-700">
                        {rows.filter(active).map((r) => {
                          const skipped = report?.checks.preprocessing?.failed ?? 0
                          return (
                            <tr key={r.key}>
                              <td className="px-4 py-3 text-zinc-800 dark:text-zinc-200">
                                <span className="font-medium">{r.label}</span>
                                <span className="block text-xs text-zinc-500 dark:text-zinc-400">{r.text}</span>
                                {r.disabledReason && <span className="block text-xs text-red-600 dark:text-red-400">{r.disabledReason}</span>}
                                {r.key === 'resize' && doneRun && preprocessed?.type === 'done' && preprocessed.resize && (
                                  <span className="mt-1 block text-xs font-medium text-zinc-700 dark:text-zinc-300" aria-label="What resizing did">{resizeSummaryText(preprocessed.resize)}</span>
                                )}
                              </td>
                              <td className="px-4 py-3 text-right">
                                {active(r) && preprocessing && stepStatus(r) === 'running' && <span role="status" aria-label={`${r.label}: running`} className="inline-flex"><SmallSpinner /></span>}
                                {r.key === 'metadata' && preprocessing && stepStatus(r) === 'running' && metadataTiming && <div className="ml-auto w-56 text-left"><TimeLeftBar timing={metadataTiming} noun="images" label="Images with their metadata written" /></div>}
                                {active(r) && preprocessing && stepStatus(r) === 'done' && <span className="rounded-full px-2 py-0.5 text-xs font-semibold bg-emerald-100 dark:bg-emerald-900/40 text-emerald-700 dark:text-emerald-300">Done</span>}
                                {doneRun && active(r) && (r.key === 'copy' && skipped > 0 ? (
                                  <button type="button" aria-label={`${openCheck === 'preprocessing' ? 'Close' : 'Open'} the skipped images`} aria-expanded={openCheck === 'preprocessing'}
                                          className="rounded-full px-2 py-0.5 text-xs font-semibold bg-amber-100 dark:bg-amber-900/40 text-amber-800 dark:text-amber-300" onClick={() => open('preprocessing')}>
                                    {skipped.toLocaleString('en-US')} skipped {openCheck === 'preprocessing' ? '⌄' : '›'}
                                  </button>
                                ) : (
                                  <span className="rounded-full px-2 py-0.5 text-xs font-semibold bg-emerald-100 dark:bg-emerald-900/40 text-emerald-700 dark:text-emerald-300">Done</span>
                                ))}
                              </td>
                            </tr>
                          )
                        })}
                      </tbody>
                    </table>
                  </div>
                )}
              </ValidationDashboard>
              {preprocessError && <p className="text-sm text-red-600 dark:text-red-400 mb-4">{preprocessError}</p>}
              {!preprocessing && !destDir && !resultsDone && (doneRun || preprocessError) && (
                <div className="flex justify-between items-center">
                  <button type="button" className={btnOutline} disabled={importing} onClick={handleBack}><span aria-hidden="true">← </span>Back</button>
                  <div className="flex items-center gap-3">
                    {doneRun && <button type="button" aria-label="Continue to save" className={btnPrimary} disabled={importing} onClick={() => setResultsDone(true)}>Continue<span aria-hidden="true"> →</span></button>}
                  </div>
                </div>
              )}
            </WizardStep>

            <WizardStep n={3} title="Review and save" status={destDir ? 'open' : prepStatus2} canEdit={false} onEdit={() => {}} badge={importing ? 'Saving…' : undefined}
                        description={destDir ? 'What was saved, and what to do with it.' : 'Available once the images are prepared.'}>
              {!destDir && (
              <>
              <p className="text-base text-zinc-600 dark:text-zinc-300 mb-4">
                Everything is ready. This saves the deployment in your local collection{plannedCollection ? <> <strong className="font-mono">{plannedCollection.collection}</strong></> : ''}.
              </p>
              <section aria-label="What is going to be saved" className="mb-4 rounded-2xl border border-zinc-200 dark:border-zinc-700 bg-zinc-50/60 dark:bg-zinc-800/30 p-5">
              <h6 className="mb-4 flex items-center gap-2 border-b border-zinc-200 dark:border-zinc-700 pb-3 text-sm font-bold uppercase tracking-wide text-zinc-800 dark:text-zinc-100">
                <svg aria-hidden="true" viewBox="0 0 24 24" className="h-5 w-5 fill-none stroke-emerald-400" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" /><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z" /></svg>
                What is going to be saved
              </h6>
              {(() => {
                const done = preprocessed?.type === 'done' ? preprocessed : null
                const savedLocation = localLocations.find((l) => l.location_id === deployment.location_id)
                const did = [effectivePreprocessSteps.has('rename') && 'renamed', effectivePreprocessSteps.has('resize') && 'resized', effectivePreprocessSteps.has('metadata') && 'tagged'].filter(Boolean) as string[]
                const rows: [string, ReactNode][] = [
                  ['Deployment', <span className="font-mono font-semibold">{deployment.deployment_id}</span>],
                  ['Location', [selectedProject?.acronym, [deployment.location_id, savedLocation?.name].filter(Boolean).join(', ')].filter(Boolean).join(' · ')],
                  ['Period', linkedVisit && deployment.start_date ? (
                    <ol aria-label="Period of the deployment" className="relative ml-2 space-y-4 border-l-2 border-zinc-300 dark:border-zinc-600">
                      {([['SD card put in the camera', linkedVisit.visit, deployment.start_date], ['SD card collected', linkedVisit.end, deployment.end_date]] as const).map(([what, visit, when]) => (
                        <li key={what} className="relative ml-5">
                          <span aria-hidden="true" className="absolute -left-[1.65rem] top-1 h-3 w-3 rounded-full border-2 border-emerald-500 bg-white dark:bg-zinc-900" />
                          <p className="font-semibold">{what}</p>
                          <p className="text-xs text-zinc-500 dark:text-zinc-400">Visit {visit.session} · {visit.actions.join(' + ')}</p>
                          <p className="font-mono text-xs">{when ? isoStamp(when, timezone) : '…'}</p>
                        </li>
                      ))}
                    </ol>
                  ) : <span className="font-mono text-xs">{isoPeriod(deployment.start_date, deployment.end_date, timezone)}</span>],
                  ['Images', done ? `${(done.processed ?? 0).toLocaleString('en-US')} prepared${did.length ? ` · ${did.join(', ').replace(/, ([^,]*)$/, ' and $1')}` : ''}${done.skipped ? ` · ${done.skipped} skipped` : ''}` : ''],
                  ['Collection', plannedCollection ? (
                    <>
                      <strong className="font-mono">{plannedCollection.collection}</strong>
                      <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">It has all the deployments whose SD cards were put in the revision <span className="font-mono">{plannedCollection.collection}</span>.</p>
                    </>
                  ) : ''],
                ]
                return (
                  <dl className="divide-y divide-zinc-200 dark:divide-zinc-700 text-sm">
                    {rows.map(([term, value]) => (
                      <div key={term} className="grid grid-cols-[7rem_1fr] gap-4 py-4">
                        <dt className="text-zinc-500 dark:text-zinc-400">{term}</dt>
                        <dd className="text-zinc-900 dark:text-zinc-100">{value}</dd>
                      </div>
                    ))}
                  </dl>
                )
              })()}
              </section>
              <div role="note" className="mb-4 flex items-start gap-4 rounded-2xl border border-amber-300 dark:border-amber-900/60 bg-amber-50 dark:bg-amber-950/30 px-6 py-5 text-amber-900 dark:text-amber-200">
                <span className="mt-0.5 text-amber-500"><Glyph className="h-6 w-6"><rect x="4" y="11" width="16" height="10" rx="2" /><path d="M8 11V7a4 4 0 0 1 8 0v4" /></Glyph></span>
                <div>
                  <p className="text-lg font-semibold">Saving seals the deployment</p>
                  <p className="text-base leading-relaxed">Do you want to save the deployment <strong>{deployment.deployment_id}</strong>{selectedProject?.acronym ? <> in <strong>{selectedProject.acronym}</strong></> : null}?</p>
                  <p className="text-base leading-relaxed">Its metadata is written and it can&rsquo;t be modified afterwards. {APP_NAME} notices if an image or its details change. Once saved, it can be uploaded.</p>
                </div>
              </div>
              {importError && <p className="text-sm text-red-600 dark:text-red-400 mb-3">{importError}</p>}
              {!destDir && (
                <div className="flex items-center justify-between gap-3">
                  <button type="button" className={`${btnOutline} flex items-center gap-2 !h-14 !px-6 text-lg`} disabled={importing} onClick={handleBack}>
                    <Glyph className="h-5 w-5"><path d="M19 12H5M11 6l-6 6 6 6" /></Glyph>Back
                  </button>
                  {preprocessed?.type !== 'done' && !preprocessing && <p className="text-xs text-amber-600 dark:text-amber-400">Prepare the images to save.</p>}
                  <button type="button" className={`${btnPrimary} flex items-center gap-2 !h-14 !px-6 text-lg`} disabled={preprocessed?.type !== 'done' || !resultsDone || !canImport || importing || preprocessing} onClick={handleImport}>
                    {importing ? <SmallSpinner /> : <Glyph className="h-5 w-5"><path d="M5 3h11l4 4v13a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1z" /><path d="M8 3v5h7V3M7 21v-7h10v7" /></Glyph>}{importing ? 'Saving…' : 'Save to my collection'}
                  </button>
                </div>
              )}
              </>
              )}
              {destDir && (
                <div className="space-y-4">
                  <div role="status" className="rounded-xl border border-emerald-300 dark:border-emerald-900 bg-emerald-50 dark:bg-emerald-950/40 px-6 py-4 text-emerald-900 dark:text-emerald-100">
                    <p className="text-lg font-semibold">Deployment saved to collection{plannedCollection ? <> <strong className="font-mono">{plannedCollection.collection}</strong></> : ''}</p>
                    <p className="text-sm text-emerald-800/90 dark:text-emerald-200/80">
                      <span className="font-mono font-semibold">{deployment.deployment_id}</span> is now in your local collection.
                      {events.some((e) => e.type === 'done' && e.sealed === false) && ' It could not be sealed — see the log.'}
                    </p>
                  </div>

                  <section aria-label="What was saved" className="rounded-2xl border border-zinc-200 dark:border-zinc-700 bg-zinc-50/60 dark:bg-zinc-800/30 p-5">
                    <button type="button" aria-expanded={savedOpen} onClick={() => setSavedOpen((o) => !o)}
                            className={`flex w-full items-center gap-2 text-left text-sm font-bold uppercase tracking-wide text-zinc-800 dark:text-zinc-100 ${savedOpen ? 'border-b border-zinc-200 dark:border-zinc-700 pb-3 mb-4' : ''}`}>
                      <svg aria-hidden="true" viewBox="0 0 24 24" className="h-5 w-5 fill-none stroke-emerald-400" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" /><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z" /></svg>
                      What was saved
                      <svg aria-hidden="true" viewBox="0 0 24 24" className={`ml-auto h-4 w-4 fill-none stroke-current transition-transform ${savedOpen ? '' : '-rotate-90'}`} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M6 9l6 6 6-6" /></svg>
                    </button>
                    {savedOpen && (() => {
                      const done = preprocessed?.type === 'done' ? preprocessed : null
                      const did = [effectivePreprocessSteps.has('rename') && 'renamed', effectivePreprocessSteps.has('resize') && 'resized', effectivePreprocessSteps.has('metadata') && 'tagged'].filter(Boolean) as string[]
                      const path = plannedCollection ? `${plannedCollection.path}/${deployment.deployment_id}` : destDir
                      return (
                        <>
                          <p className="text-base text-zinc-900 dark:text-zinc-100">
                            {done ? `${(done.processed ?? 0).toLocaleString('en-US')} images${did.length ? ` · ${did.join(', ').replace(/, ([^,]*)$/, ' and $1')}` : ''}${done.skipped ? ` · ${done.skipped} skipped` : ''}` : 'Images saved'}
                          </p>
                          <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400">Metadata written and sealed. {APP_NAME} will notice if an image or its details change.</p>
                          {linkedVisit && (
                            <p className="mt-1 text-sm text-zinc-500 dark:text-zinc-400">
                              Obtained from the SD card{(sdCard || linkedVisit.visit.sd) ? <> <strong>{sdCard || linkedVisit.visit.sd}</strong></> : ''} that was put in the camera in the field during the visit <strong>{linkedVisit.visit.session}</strong> at <strong>{linkedVisit.visit.location_id}</strong> (<strong>{formatVisitWhen(linkedVisit.visit)}</strong>) and collected from the field during the visit <strong>{linkedVisit.end.session}</strong> at <strong>{linkedVisit.end.location_id}</strong> (<strong>{formatVisitWhen(linkedVisit.end)}</strong>).
                            </p>
                          )}
                          {plannedCollection && (
                            <>
                              <p className="mt-4 text-xs text-zinc-500 dark:text-zinc-400">Collection</p>
                              <p className="text-sm text-zinc-800 dark:text-zinc-200"><strong className="font-mono">{plannedCollection.collection}</strong>, which has all the deployments whose SD cards were put in the revision <span className="font-mono">{plannedCollection.collection}</span>.</p>
                            </>
                          )}
                          <div className="mt-4 flex flex-wrap gap-2">
                            <button type="button" className={`${btnOutline} inline-flex items-center gap-2`} onClick={handleOpenFolder}>
                              <Glyph className="h-4 w-4"><path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" /></Glyph>Open folder
                            </button>
                            <button type="button" className={`${btnOutline} inline-flex items-center gap-2`} onClick={() => { void navigator.clipboard?.writeText(path)?.then(() => setCopied(true), () => {}) }}>
                              <Glyph className="h-4 w-4"><rect x="9" y="9" width="11" height="11" rx="2" /><path d="M5 15V6a2 2 0 0 1 2-2h9" /></Glyph>{copied ? 'Copied' : 'Copy path'}
                            </button>
                          </div>
                          {openFolderError && <p className="text-sm text-red-600 dark:text-red-400 mt-2">{openFolderError}</p>}
                        </>
                      )
                    })()}
                  </section>

                  <div role="group" aria-label="What next">
                    <section aria-label="Upload" className="rounded-2xl border border-zinc-200 dark:border-zinc-700 bg-zinc-50/60 dark:bg-zinc-800/30 p-5">
                      <h6 className="flex items-center justify-between gap-2 border-b border-zinc-200 dark:border-zinc-700 pb-3 mb-4 text-sm font-bold uppercase tracking-wide text-zinc-800 dark:text-zinc-100">
                        <span className="flex items-center gap-2">
                          <svg aria-hidden="true" viewBox="0 0 24 24" className="h-5 w-5 fill-none stroke-sky-400" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">{ICON_PATHS.upload}</svg>
                          Upload
                        </span>
                        <span className="rounded-full px-2.5 py-1 text-xs font-semibold normal-case tracking-normal bg-amber-100 dark:bg-amber-900/40 text-amber-800 dark:text-amber-300">Not uploaded yet</span>
                      </h6>
                      <p className="mb-4 text-sm text-zinc-600 dark:text-zinc-300">Send this deployment to TRAPPER now, or do it later from the deployments menu.</p>
                      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                        {onUpload && selectedProjectId && plannedCollection && (
                          <button type="button" className={`${btnPrimary} inline-flex items-center justify-center gap-2 !h-14 text-base`}
                                  onClick={() => onUpload({ researchProjectId: selectedProjectId, collection: plannedCollection.collection })}>
                            <Glyph className="h-5 w-5">{ICON_PATHS.upload}</Glyph>Upload to TRAPPER
                          </button>
                        )}
                        {queue ? (
                          <button type="button" className={`${onUpload && selectedProjectId && plannedCollection ? btnOutline : btnPrimary} inline-flex items-center justify-center gap-2 !h-14 text-base`} onClick={queue.next ? queue.onNext : queue.onStop}>
                            <Glyph className="h-5 w-5"><path d="M5 12h14M13 6l6 6-6 6" /></Glyph>{queue.next ? `Next: ${queue.next} (${queue.index + 2} of ${queue.total})` : 'Finish'}
                          </button>
                        ) : (
                          <button type="button" className={`${onUpload && selectedProjectId && plannedCollection ? btnOutline : btnPrimary} inline-flex items-center justify-center gap-2 !h-14 text-base`} onClick={handleStartOver}>
                            <Glyph className="h-5 w-5"><path d="M12 5v14M5 12h14" /></Glyph>Add another deployment
                          </button>
                        )}
                      </div>
                    </section>
                    {((onDeploymentsMenu ?? onBack) || onMainMenu) && (
                      <div className="mt-4 flex flex-wrap items-center gap-x-6 gap-y-2 text-sm text-zinc-500 dark:text-zinc-400">
                        <span>Or go back to</span>
                        {(onDeploymentsMenu ?? onBack) && <button type="button" className="text-zinc-800 dark:text-zinc-200 hover:text-blue-600 dark:hover:text-blue-400" onClick={onDeploymentsMenu ?? onBack}><span aria-hidden="true">← </span>{onDeploymentsMenu ? 'Deployments menu' : 'Menu'}</button>}
                        {onMainMenu && <button type="button" className="text-zinc-800 dark:text-zinc-200 hover:text-blue-600 dark:hover:text-blue-400" onClick={onMainMenu}><span aria-hidden="true">← </span>Main menu</button>}
                      </div>
                    )}
                  </div>
                </div>
              )}
            </WizardStep>
          </div>
        )
      })()}

      {/* Navigation */}
      <div className="flex justify-between items-end mt-10">
        {destDir ? (
          <div />
        ) : stepKey === 'origin' ? (
          <div />  // its own Back and Continue are in the step
        ) : stepKey === 'dates' && originOpen !== 3 ? (
          <div />  // its own Back is in the step
        ) : stepKey === 'dates' ? (
          <button type="button" className={btnOutline} onClick={() => setOriginOpen(2)}><span aria-hidden="true">← </span>Back</button>
        ) : stepKey === 'images' && imagesOpen === 2 ? (
          <div />  // its own Back is in the step
        ) : step > 0 && !(stepKey === 'prepare' && !preprocessing && !resultsDone && (preprocessed?.type === 'done' || preprocessError)) && !(stepKey === 'prepare' && resultsDone && !destDir) && !(stepKey === 'images' && imagesOpen === 3) ? (
          <button type="button" className={btnOutline} disabled={importing || preprocessing} onClick={handleBack}><span aria-hidden="true">← </span>Back</button>
        ) : stepKey === 'images' && imagesOpen === 3 ? (
          <button type="button" className={btnOutline} disabled={validating} onClick={() => setImagesOpen(2)}><span aria-hidden="true">← </span>Back</button>
        ) : (
          <div />
        )}

        {!destDir && stepKey === 'images' && (imagesOpen === 3 || (imagesOpen === 2 && runnableImageChecks.length === 0)) && (      // only when the results are the step open — or there is nothing to run —: before, the step open has its own button; and not active while the checks run
          <div className="flex flex-col items-end gap-1">
            {scan && !validating && !requiredImageChecksOk && <p className="text-xs text-amber-600 dark:text-amber-400">Run the checks and resolve the ones set to Must pass to continue.</p>}
            <button type="button" className={btnPrimary} disabled={!scan || validating || !requiredImageChecksOk} onClick={() => setStep((s) => s + 1)}>Continue<span aria-hidden="true"> →</span></button>
          </div>
        )}
        {!destDir && stepKey === 'dates' && originOpen === 3 && (      // only when step 3, More details, is the one open: before it, the step open has its own Continue
          <div className="flex flex-col items-end gap-1 max-w-md">
            <button type="button" className={`${btnPrimary} flex items-center gap-2`} disabled={!originReady || !newDetailsReady || savingDetails} onClick={handleContinueFromDeployment}>
              {savingDetails && <SmallSpinner />}
              {savingDetails ? 'Saving…' : <>Continue<span aria-hidden="true"> →</span></>}
            </button>
          </div>
        )}
        {!destDir && stepKey === 'checks' && (checksOpen === 2 || runnableDeploymentChecks.length === 0) && (      // likewise: the results are open, or there is nothing to run
          <div className="flex flex-col items-end gap-1">
            {!checkingDeployment && !requiredDeploymentChecksOk && <p className="text-xs text-amber-600 dark:text-amber-400">Run the checks and resolve the ones set to Must pass to continue.</p>}
            <button type="button" className={btnPrimary} disabled={checkingDeployment || !requiredDeploymentChecksOk} onClick={() => setStep((s) => s + 1)}>Continue<span aria-hidden="true"> →</span></button>
          </div>
        )}
      </div>
    </div>
    </>
  )
}
