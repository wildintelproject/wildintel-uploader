import { useEffect, useRef, useState, type ReactNode } from 'react'
import { api } from '../api'
import { PageHeader, UTIL_ICONS } from '../components/TaskCard'
import WizardStep from '../components/WizardStep'
import { DEFAULT_PROJECT_CHANGED } from '../components/DefaultResearchProject'
import { EMPTY_RESEARCH_PROJECT } from '../types'
import type { Location, ResearchProject, TrapperRoleName } from '../types'
import { isUtcZone, isValidTimezone } from '../deploymentValidation'
import { validateResearchProject } from '../researchProjectValidation'
import { NO_CREDENTIALS, btnOutline, btnPrimary, hintClass, inputClass, labelClass } from './ImportDeploymentPage'
import SearchSelect from '../components/SearchSelect'
import SetupList from '../components/SetupList'
import { TAB, TABS, TAB_OFF, TAB_ON } from '../components/tabStyles'
import { PAGE_CLASS } from '../components/PageBar'
import { Glyph } from '../components/ViewSwitch'
import Notice from '../components/Notice'
import { APP_NAME } from '../appName'

const ROLES: { value: TrapperRoleName; label: string }[] = [
  { value: 'principalInvestigator', label: 'Principal investigator' },
  { value: 'contact', label: 'Contact' },
  { value: 'rightsHolder', label: 'Rights holder' },
  { value: 'publisher', label: 'Publisher' },
  { value: 'contributor', label: 'Contributor' },
]

const ZONES: string[] = typeof Intl !== 'undefined' && 'supportedValuesOf' in Intl ? (Intl as unknown as { supportedValuesOf: (k: string) => string[] }).supportedValuesOf('timeZone') : ['UTC']

interface Outcome { added: string[]; skipped: string[]; problems: string[] }
interface Result { code: string; warnings: string[]; project: Outcome; trappers: Outcome; roles: Outcome; sites: Outcome; cameras: Outcome; cards: Outcome; made: boolean; dataDir?: string }

const ADDED = 'rounded-full border border-zinc-200 dark:border-zinc-700 px-3 py-1 font-mono text-xs text-zinc-500 dark:text-zinc-400'
const CARD = 'rounded-2xl border border-zinc-200 dark:border-zinc-700 bg-zinc-50/60 dark:bg-zinc-800/30 p-5'
const HEAD = 'flex items-center gap-2 border-b border-zinc-200 dark:border-zinc-700 pb-3 mb-4 text-sm font-bold uppercase tracking-wide text-zinc-800 dark:text-zinc-100'
/** The book that heads the cards of what is going to be done and of what was done, as in the review of the visits. */
const BOOK = <svg aria-hidden="true" viewBox="0 0 24 24" className="h-5 w-5 fill-none stroke-emerald-400" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" /><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z" /></svg>
const BIG = `${btnPrimary} inline-flex w-full items-center justify-center gap-2 !h-14 text-base`

const none = (): Outcome => ({ added: [], skipped: [], problems: [] })
const roleName = (r: string) => ROLES.find((x) => x.value === r)?.label ?? r
const message = (e: unknown, fallback: string) => (e instanceof Error ? e.message : fallback)

interface TrapperIn { username: string; name: string; affiliation: string; email: string }
interface RoleIn { trapper: string; role: string }
interface SiteIn { id: string; name: string; latitude: number; longitude: number; timezone: string; ignoreDst: boolean; trapperPk?: number }
interface ItemIn { label: string; a: string; b: string }   // a camera: its serial number and its model; an SD card: its brand and its capacity

/** The initial setup: a guide that asks, step by step, for the research project, its trappers and their roles, its sites, its cameras and its SD cards; then says what it is going to do, does it, and says what was done. */
export default function SetupWizardPage({ onBack, onMainMenu, onRegisterVisit }: { onBack: () => void; onMainMenu?: () => void; onRegisterVisit?: () => void }) {
  const [step, setStep] = useState(1)
  const [optional, setOptional] = useState(false)   // the optional steps (3–7) were gone through: the review goes back to the last of them, not to the data folder
  const [typed, setTyped] = useState({ acronym: '', name: '' })   // the research project as entered by hand
  // Or as it is in TRAPPER: how it is being entered, the list once it is asked for, and the one picked.
  const [source, setSource] = useState<'manual' | 'trapper'>('manual')
  const [trapperList, setTrapperList] = useState<ResearchProject[] | null>(null)
  const [picked, setPicked] = useState<ResearchProject | null>(null)
  const [trapperUrl, setTrapperUrl] = useState('')
  const [trapperError, setTrapperError] = useState<string | null>(null)
  const asked = useRef(0)   // the last request made to TRAPPER: the answer of an older one is not listened to
  const [serverRead, setServerRead] = useState<'known' | 'reading' | 'failed'>('known')   // whether it is known which TRAPPER server the settings have, since they were closed
  const settingsRead = useRef(0)   // the same for the settings, read again each time they are closed
  const copied = useRef<number | null>(null)   // the TRAPPER project already copied into what is entered by hand
  const [dataDir, setDataDir] = useState('')   // starts as the one Camtrap Flow has now
  const [currentDir, setCurrentDir] = useState('')
  const [browsing, setBrowsing] = useState(false)
  const [projectCount, setProjectCount] = useState<number | null>(null)   // how many research projects there are: the data folder is asked for only with the first
  const [known, setKnown] = useState<string[]>([])   // the trappers that exist, to give roles to
  const [trappers, setTrappers] = useState<TrapperIn[]>([])
  const [roles, setRoles] = useState<RoleIn[]>([])
  const [sites, setSites] = useState<SiteIn[]>([])
  const [cameras, setCameras] = useState<ItemIn[]>([])
  const [cards, setCards] = useState<ItemIn[]>([])
  const [applying, setApplying] = useState(false)
  const [result, setResult] = useState<Result | null>(null)

  useEffect(() => {
    api.listResearchProjects().then((r) => setProjectCount(r.results.length)).catch(() => setProjectCount(0))
    api.getSettings().then((s) => { setKnown((s.FIELDWORK?.trappers ?? []).map((t) => t.name)); setCurrentDir(s.DATA?.dir ?? ''); setTrapperUrl(s.TRAPPER?.base_url ?? ''); setDataDir((d) => d || (s.DATA?.dir ?? '')) }).catch(() => {})
  }, [])

  /** Asks TRAPPER, with the account of the settings, for the research projects it has. */
  async function askTrapper() {
    setTrapperList(null); setTrapperError(null)
    const mine = ++asked.current
    try {
      const { results } = await api.trapperResearchProjects(NO_CREDENTIALS)
      if (mine !== asked.current) return
      setTrapperList(results)
      // what was picked is as TRAPPER has it now; if it is no longer there, it is let go with its locations
      if (picked) {
        const now = results.find((p) => p.pk === picked.pk) ?? null
        setPicked(now)
        if (!now) dropTrapperSites()
      }
    } catch (e) {
      if (mine !== asked.current) return
      setTrapperError(`${message(e, 'Could not reach TRAPPER.')} Check the TRAPPER account in the settings (⚙️) and try again.`)
    }
  }

  /** The settings can be changed with the setup open: what was taken from one TRAPPER server is not of another. */
  const settingsChanged = useRef<() => void>(() => {})
  settingsChanged.current = () => {
    // a setup that is done has nothing left to protect, and what it says it did stays; one that failed can still be made
    if (step === 9 && result?.project.problems.length === 0) return
    const mine = ++settingsRead.current
    setServerRead('reading')
    api.getSettings().then((s) => {
      if (mine !== settingsRead.current) return
      setServerRead('known')
      const url = s.TRAPPER?.base_url ?? ''
      if (url === trapperUrl) return
      setTrapperUrl(url)
      asked.current += 1
      setTrapperList(null); setPicked(null); dropTrapperSites(); copied.current = null
      setTrapperError(source === 'trapper' ? 'The TRAPPER server changed in the settings: refresh and choose the research project again.' : null)
      if (source === 'trapper' && picked) { setResult(null); setStep(1) }
    }).catch(() => { if (mine === settingsRead.current) setServerRead('failed') })   // nothing of TRAPPER is kept until it is read
  }
  useEffect(() => {
    const changed = () => settingsChanged.current()
    window.addEventListener(DEFAULT_PROJECT_CHANGED, changed)
    return () => window.removeEventListener(DEFAULT_PROJECT_CHANGED, changed)
  }, [])

  function takeFromTrapper(pk: string) {
    const found = trapperList?.find((p) => String(p.pk) === pk)
    if (!found) return
    if (validateResearchProject({ ...EMPTY_RESEARCH_PROJECT, name: found.name, acronym: (found.acronym ?? '').trim() }).acronym) {
      setTrapperError(`“${found.name}” has no acronym of 3 to 10 characters in TRAPPER: enter it by hand.`)
      return
    }
    if (found.pk !== picked?.pk) dropTrapperSites()
    setPicked(found); setTrapperError(null)
  }

  /** The locations taken from TRAPPER were of the project that was linked: they leave with it. */
  function dropTrapperSites() {
    setSites((l) => l.filter((x) => x.trapperPk === undefined))
  }

  function fromTrapper() {
    setSource('trapper'); setTrapperError(null)
    if (!trapperList) void askTrapper()
  }

  /** What was taken stays in the fields, to be changed: it is then a project of its own, not linked to TRAPPER. */
  function byHand() {
    if (source === 'manual') return
    if (picked) {
      // copied once: what is changed by hand afterwards is kept when going to TRAPPER and back
      if (copied.current !== picked.pk) setTyped({ acronym: (picked.acronym ?? '').trim(), name: picked.name })
      copied.current = picked.pk
      dropTrapperSites()
    }
    setSource('manual'); setTrapperError(null)
  }

  const linked = source === 'trapper'
  const trapperPk = linked ? picked?.pk ?? null : null
  const acronym = linked ? (picked?.acronym ?? '').trim() : typed.acronym
  const name = linked ? picked?.name ?? '' : typed.name
  const code = acronym.trim()

  /** The locations ticked in TRAPPER join the ones entered. */
  function addTrapperSites(chosen: Location[]) {
    setSites((l) => [...l, ...chosen.filter((t) => !l.some((x) => lower(x.id) === lower(t.location_id))).map((t) => {
      const timezone = t.timezone && isValidTimezone(t.timezone) ? t.timezone : 'UTC'
      return { id: t.location_id, name: t.name ?? '', latitude: t.latitude!, longitude: t.longitude!, timezone, ignoreDst: !!t.ignore_dst && !isUtcZone(timezone ?? ''), trapperPk: t.pk }
    })])
  }
  const draft = { ...EMPTY_RESEARCH_PROJECT, name, acronym: code }
  const errors = validateResearchProject(draft)
  const unconfirmed = linked && !trapperList   // asked again, what is picked may not be there any more: nothing goes on until TRAPPER says it is
  const projectOk = !errors.name && !errors.acronym && !unconfirmed
  const folderStep = !(projectCount && projectCount > 0)   // the data folder is common to every research project: it is asked for with the first one, and not again
  const num = (n: number) => (folderStep ? n : n - 1)   // the number a step shows
  const range = `${num(3)}–${num(7)}`
  const dataDirError = dataDir.trim() === '' ? 'The data folder is needed.' : !/^(\/|~|[A-Za-z]:[\\/]|\\\\)/.test(dataDir.trim()) ? 'An absolute path (or one starting with ~).' : null
  const chosenDir = dataDir.trim()
  const choices = (
    <div className="flex flex-wrap gap-2">
      <button type="button" className={btnOutline} disabled={dataDirError !== null} onClick={() => { setOptional(true); setStep(3) }}>Configure optional entities ({range})<span aria-hidden="true"> →</span></button>
      <button type="button" className={btnPrimary} disabled={dataDirError !== null} onClick={() => { setOptional(false); setStep(8) }}>Finish setup &amp; skip optional steps<span aria-hidden="true"> →</span></button>
    </div>
  )
  const optionalNote = <p className={hintClass}>Steps {range} are optional: the trappers, roles, locations, cameras and SD cards are created automatically when you load your first field file.</p>
  const people = [...new Set([...known, ...trappers.map((t) => t.name)])]

  const status = (n: number) => (n < step ? 'done' : n === step ? 'open' : 'locked') as 'done' | 'open' | 'locked'
  const summary = (list: string[], noun: string): ReactNode => (list.length === 0 ? 'Skipped: they can be added later in Settings › Entities, or created from the field files.' : `${list.length} ${list.length === 1 ? noun.slice(0, -1) : noun} entered: ${list.join(', ')}`)
  const next = () => setStep((s) => s + 1)
  /** A step passed is opened again, to change what was entered, until the setup is made: the ones after it wait for it again, with what they had. */
  const canEdit = step <= 8 && !applying
  const edit = (n: number) => { if (n >= 3) setOptional(true); setStep(n) }
  const lower = (x: string) => x.trim().toLowerCase()

  /** What the review says is going to be done, line by line. */
  const plan: [string, ReactNode][] = [
    ['Research project', <><span className="font-mono">{code}</span> — {name.trim()}{trapperPk !== null && ' (from TRAPPER)'}</>],
    ['Data folder', <><span className="font-mono">{chosenDir || '—'}</span>{!folderStep && <span className="block font-sans text-xs text-zinc-500 dark:text-zinc-400">The same for every research project: it is changed in Settings › General.</span>}</>],
    ['Trappers', trappers.length ? trappers.map((t) => t.name).join(', ') : '—'],
    ['Roles', roles.length ? roles.map((r) => `${r.trapper} · ${roleName(r.role)}`).join(', ') : '—'],
    ['Locations', sites.length ? sites.map((x) => x.id).join(', ') : '—'],
    ['Cameras', cameras.length ? cameras.map((c) => c.label).join(', ') : '—'],
    ['SD cards', cards.length ? cards.map((c) => c.label).join(', ') : '—'],
  ]

  /** Keeps everything that was entered, a kind after the other, saying what each did: what is kept already is left as it is. The research project comes first — the rest hangs from it. */
  async function apply() {
    setApplying(true)
    const r: Result = { code, warnings: [], project: none(), trappers: none(), roles: none(), sites: none(), cameras: none(), cards: none(), made: false }
    if (dataDir.trim() && dataDir.trim() !== currentDir) {
      try { await api.setDataDir(dataDir); r.dataDir = dataDir.trim() } catch (e) {
        r.project.problems.push(message(e, 'The data folder could not be changed.'))
        setResult(r); setStep(9); setApplying(false)
        return   // the research project would be made in the wrong folder
      }
    }
    let project = code   // the acronym as it is kept, which names its folder: what follows is kept under it
    let linkedSites = true   // whether the locations taken from TRAPPER stay linked to it: only if their research project is
    try {
      const { results } = await api.listResearchProjects()
      const here = results.find((p) => lower(p.acronym) === lower(code))
      if (here) {
        project = here.acronym
        r.code = project   // said as it is kept
        r.project.skipped.push(code)
        if (trapperPk !== null && here.trapper_pk !== trapperPk) {
          linkedSites = false
          r.warnings.push(`${code} was here already and is left as it is: it has not been linked to TRAPPER.`)
        }
      }
      else { await api.saveResearchProject({ ...draft, trapper_pk: trapperPk }); r.project.added.push(code) }
    } catch (e) {
      r.project.problems.push(message(e, 'The research project could not be kept.'))
      setResult(r); setStep(9); setApplying(false)
      return   // nothing else can be kept without it
    }
    if (trappers.length) {
      try {
        const done = await api.setupTrappers(trappers.map((t) => ({ username: t.username, name: t.name, affiliation: t.affiliation || undefined, email: t.email || undefined })))
        const byUser = new Map(trappers.map((t) => [lower(t.username), t.name]))
        r.trappers.added = done.added.map((u) => byUser.get(lower(u)) ?? u)
        r.trappers.skipped = done.skipped.map((u) => byUser.get(lower(u)) ?? u)
      } catch (e) { r.trappers.problems.push(message(e, 'The trappers could not be kept.')) }
    }
    if (roles.length) {
      try { r.roles.added = (await api.setupRoles(project, roles)).added.map(([t, role]) => `${t} · ${roleName(role)}`) } catch (e) { r.roles.problems.push(message(e, 'The roles could not be kept.')) }
    }
    // a location saved again is replaced: of a project that was here already, the ones it has are left as they are
    let kept = new Set<string>()
    let toKeep = sites
    if (sites.length && r.project.skipped.length) {
      try { kept = new Set((await api.listLocalLocations(project)).results.map((l) => lower(l.location_id))) } catch (e) {
        r.sites.problems.push(message(e, 'The locations could not be kept.'))
        toKeep = []
      }
    }
    for (const site of toKeep) {
      if (kept.has(lower(site.id))) { r.sites.skipped.push(site.id); continue }
      try {
        await api.saveLocalLocation(project, { location_id: site.id, name: site.name || null, timezone: site.timezone, ignore_dst: site.ignoreDst, latitude: site.latitude, longitude: site.longitude, coordinate_uncertainty: null, trapper_pk: linkedSites ? site.trapperPk ?? null : null, status: 'pending' })
        r.sites.added.push(site.id)
      } catch (e) { r.sites.problems.push(`${site.id}: ${message(e, 'it could not be kept.')}`) }
    }
    for (const [kind, list, out] of [['cameras', cameras, r.cameras], ['sd_cards', cards, r.cards]] as const) {
      if (!list.length) continue
      try {
        const done = await api.setupFieldItems(project, kind, list.map((i) => (kind === 'cameras' ? { label: i.label, camera_id: i.a || undefined, camera_model: i.b || undefined } : { label: i.label, brand: i.a || undefined, capacity: i.b || undefined })))
        out.added = done.added; out.skipped = done.skipped
      } catch (e) { out.problems.push(message(e, `The ${kind === 'cameras' ? 'cameras' : 'SD cards'} could not be kept.`)) }
    }
    try { await api.setDefaultResearchProject(project); window.dispatchEvent(new Event(DEFAULT_PROJECT_CHANGED)); r.made = true } catch { /* the project is kept: it is chosen in the header */ }
    setResult(r); setStep(9); setApplying(false)
  }

  const lines: [string, ReactNode][] = result ? [
    ['Research project', result.project.added.length ? `${result.code} created` : result.project.skipped.length ? `${result.code} was kept already — left as it is` : '—'],
    ...(result.dataDir ? [['Data folder', result.dataDir] as [string, ReactNode]] : []),
    ['Trappers added', result.trappers.added.join(', ') || '—'],
    ...(result.trappers.skipped.length ? [['Trappers kept already — left as they are', result.trappers.skipped.join(', ')] as [string, ReactNode]] : []),
    ['Roles added', result.roles.added.join(', ') || '—'],
    ['Locations added', result.sites.added.join(', ') || '—'],
    ...(result.sites.skipped.length ? [['Locations kept already — left as they are', result.sites.skipped.join(', ')] as [string, ReactNode]] : []),
    ['Cameras added', result.cameras.added.join(', ') || '—'],
    ...(result.cameras.skipped.length ? [['Cameras kept already — left as they are', result.cameras.skipped.join(', ')] as [string, ReactNode]] : []),
    ['SD cards added', result.cards.added.join(', ') || '—'],
    ...(result.cards.skipped.length ? [['SD cards kept already — left as they are', result.cards.skipped.join(', ')] as [string, ReactNode]] : []),
    ...(result.made ? [['Default research project', result.code] as [string, ReactNode]] : []),
  ] : []
  const problems = result ? [...result.warnings, ...result.project.problems, ...result.trappers.problems, ...result.roles.problems, ...result.sites.problems, ...result.cameras.problems, ...result.cards.problems] : []


  return (
    <div className={PAGE_CLASS}>
      <datalist id="setup-zones">{ZONES.map((z) => <option key={z} value={z} />)}</datalist>
      <PageHeader icon={UTIL_ICONS.setup} title="Initial setup" parent="Utilities" onParent={onBack}
        description={folderStep ? 'Create your first research project and choose where your data is kept. The rest is optional.' : 'Create a research project. The rest is optional.'} />

      <WizardStep n={1} title="The research project" required status={status(1)} canEdit={canEdit} sealed={step === 9} onEdit={() => edit(1)}
                  summary={<><span className="font-mono">{code}</span> — {name.trim()}</>} description="A short acronym (it also names its folder, for example DONA_24) and its full name. Everything else can be filled in later in Settings › Entities.">
        {step === 1 && (
          <form onSubmit={(e) => { e.preventDefault(); if (projectOk && folderStep) next() }} className="grid grid-cols-1 gap-3 sm:grid-cols-2" aria-label="The research project">
            <div className="flex flex-wrap items-center justify-between gap-3 sm:col-span-2">
              <div role="group" aria-label="Where the research project comes from" className={TABS}>
                <button type="button" aria-pressed={linked} className={`${TAB} ${linked ? TAB_ON : TAB_OFF}`} onClick={fromTrapper}>
                  <Glyph className="h-4 w-4"><path d="M21 12a9 9 0 0 1-15.5 6.2M3 12A9 9 0 0 1 18.5 5.8M18 2v4h-4M6 22v-4h4" /></Glyph>{trapperPk === null ? 'Import from TRAPPER' : 'Imported from TRAPPER'}
                </button>
                <button type="button" aria-pressed={!linked} className={`${TAB} ${linked ? TAB_OFF : TAB_ON}`} onClick={byHand}>
                  <Glyph className="h-4 w-4"><path d="M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z" /></Glyph>Enter manually
                </button>
              </div>
              {trapperPk !== null && (
                <p className="flex flex-wrap items-center gap-3 rounded-lg border border-emerald-600/40 bg-emerald-50 dark:bg-emerald-950/40 px-3 py-1.5 text-sm text-emerald-700 dark:text-emerald-300">
                  <span>● Synced with <span className="font-mono">{code}</span></span>
                  <button type="button" className="font-semibold text-zinc-800 dark:text-zinc-100 hover:underline" onClick={() => void askTrapper()}>↶ Refresh</button>
                </p>
              )}
              {!linked && picked && (
                <p role="status" className="rounded-lg border border-amber-600/40 bg-amber-50 dark:bg-amber-950/40 px-3 py-1.5 text-sm text-amber-700 dark:text-amber-300">
                  ⚠ Entered by hand — the fields are editable and the project is not linked to TRAPPER.
                </p>
              )}
            </div>
            {linked && (
              <div className="space-y-3 rounded-xl border border-zinc-200 dark:border-zinc-700 p-4 sm:col-span-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-sm font-semibold text-zinc-800 dark:text-zinc-200">TRAPPER research project</p>
                  <div className="flex flex-wrap items-center gap-3 text-sm">
                    {trapperList && <span className="text-emerald-700 dark:text-emerald-400">● Connected to <span className="font-mono">{trapperUrl || 'TRAPPER'}</span></span>}
                    <button type="button" className={btnOutline} disabled={!trapperList && !trapperError} onClick={() => void askTrapper()}>Refresh</button>
                  </div>
                </div>
                {trapperList && (
                  <SearchSelect id="setup-trapper" ariaLabel="Research project in TRAPPER" value={picked ? String(picked.pk) : ''} onChange={takeFromTrapper}
                                placeholder={trapperList.length ? 'Choose the research project' : 'TRAPPER has no research projects'} filterPlaceholder="Filter by acronym or name"
                                options={trapperList.map((p) => ({ value: String(p.pk), title: p.acronym || p.name, subtitle: p.acronym ? p.name : undefined }))}
                                renderPicked={(o) => <><span className="mr-3 rounded border border-blue-400/50 bg-blue-500/10 px-2 py-0.5 text-blue-700 dark:text-blue-300">{o.title}</span><span className="font-sans">{o.subtitle}</span></>} />
                )}
                {!trapperList && !trapperError && <p role="status" className={hintClass}>Connecting to TRAPPER…</p>}
                {trapperError && <p role="alert" className="text-sm text-red-600 dark:text-red-400">{trapperError}</p>}
              </div>
            )}
            {([['acronym', 'Acronym', acronym, errors.acronym], ['name', 'Name', name, undefined]] as const).map(([key, label, value, error]) => (
              <div key={key}>
                <div className="flex items-center justify-between gap-2">
                  <label className={labelClass} htmlFor={`setup-${key}`}>{label} *</label>
                  {trapperPk !== null && <span className="mb-1 rounded-full border border-emerald-600/40 px-2 text-xs text-emerald-700 dark:text-emerald-400">Synced from TRAPPER</span>}
                </div>
                <div className="relative">
                  <input id={`setup-${key}`} className={`${inputClass} ${linked ? 'pr-9' : ''} ${key === 'acronym' ? 'font-mono' : ''}`} value={value} readOnly={linked}
                         onChange={(e) => setTyped((t) => ({ ...t, [key]: e.target.value }))} />
                  {linked && <span className="pointer-events-none absolute inset-y-0 right-3 flex items-center text-zinc-400"><Glyph className="h-4 w-4"><path d="M6 11h12a1 1 0 0 1 1 1v8a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1v-8a1 1 0 0 1 1-1zM8 11V7a4 4 0 0 1 8 0v4" /></Glyph></span>}
                </div>
                {value && error && <p className="mt-1 text-xs text-red-600 dark:text-red-400">{error}</p>}
              </div>
            ))}
            {linked && (
              <p className={`${hintClass} sm:col-span-2`}>
                Synced from TRAPPER, where it is changed — switch to <button type="button" className="text-blue-600 dark:text-blue-400 hover:underline" onClick={byHand}>Enter manually</button> to override.
              </p>
            )}
            {folderStep
              ? <div className="sm:col-span-2"><button type="submit" className={btnPrimary} disabled={!projectOk || projectCount === null}>Continue<span aria-hidden="true"> →</span></button></div>
              : <div className="space-y-3 sm:col-span-2">
                  <Notice kind="info" role="status"><span>
                    <span className="break-all font-mono">{currentDir}/<strong className="text-blue-600 dark:text-blue-400">{code}</strong></span>
                    <span className="mt-1 block text-zinc-500 dark:text-zinc-400">The data folder is the same for every research project: it is changed in Settings › General.</span>
                  </span></Notice>
                  <div className="flex justify-end border-t border-zinc-200 dark:border-zinc-700 pt-4">{projectOk ? choices : <button type="button" className={btnPrimary} disabled>Continue<span aria-hidden="true"> →</span></button>}</div>
                  {optionalNote}
                </div>}
          </form>
        )}
      </WizardStep>

      {folderStep && (
      <WizardStep n={2} title="The data folder" required status={status(2)} canEdit={canEdit} sealed={step === 9} onEdit={() => edit(2)}
                  summary={<span className="font-mono">{chosenDir}</span>} description={`Where ${APP_NAME} keeps what it makes. Keep the proposed folder or choose another.`}>
        {step === 2 && (
          <div className="space-y-3">
            <label className={labelClass} htmlFor="setup-data-dir">Data folder</label>
            <div className="flex flex-wrap items-center gap-2">
              <input id="setup-data-dir" className={`${inputClass} font-mono !w-auto min-w-0 flex-1 basis-72`} value={dataDir} onChange={(e) => setDataDir(e.target.value)} />
              <button type="button" className={btnOutline} aria-label="Browse for the data folder" disabled={browsing}
                      onClick={async () => { setBrowsing(true); try { const { path } = await api.browseFolder('Select the data folder'); if (path) setDataDir(path) } catch { /* no native dialog: the path can be typed */ } finally { setBrowsing(false) } }}>{browsing ? 'Browsing…' : 'Choose folder…'}</button>
              <button type="button" className={btnOutline} onClick={() => setDataDir(currentDir)} disabled={dataDir === currentDir}>Use the proposed one</button>
            </div>
            {dataDirError && dataDir !== '' && <p className="text-xs text-red-600 dark:text-red-400">{dataDirError}</p>}
            <p className={hintClass}>The one {APP_NAME} proposes is already filled in: keep it, or choose another. What is already kept in another folder is not moved.</p>
            <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
              <button type="button" className={btnOutline} onClick={() => setStep(1)}><span aria-hidden="true">← </span>Back</button>
              {choices}
            </div>
            {optionalNote}
          </div>
        )}
      </WizardStep>
      )}

      <WizardStep n={num(3)} action={status(3) === 'open' && <span className={ADDED}>{trappers.length} added</span>} title="The trappers" optional="Optional · From visits CSV or Settings" status={status(3)} skipped={trappers.length === 0} canEdit={canEdit} sealed={step === 9} onEdit={() => edit(3)} summary={summary(trappers.map((t) => t.name), 'trappers')} description="The trappers who go to the field, written as in the field files. Add them now, or skip: they are created when you load the visits.">
        {step === 3 && (
          <SetupList noun="trapper" rows={trappers.map((t) => ({ ...t, key: t.username }))} onRemove={(k) => setTrappers((l) => l.filter((t) => t.username !== k))} onContinue={next} onSkip={next}
            fields={[{ name: 'username', label: 'Username', required: true, placeholder: 'ana.perez', hint: `Short, with no spaces: it is how ${APP_NAME} and TRAPPER know the trapper.` }, { name: 'name', label: 'Full name', required: true, placeholder: 'Ana Pérez', hint: 'As it is written in the field form.' }, { name: 'affiliation', label: 'Affiliation', placeholder: 'Estación Biológica de Doñana' }, { name: 'email', label: 'Email', placeholder: 'ana.perez@ebd.csic.es' }]}
            onAdd={(v) => {
              if (/\s/.test(v.username.trim())) throw new Error('A username has no spaces, for example ana.perez.')
              if (v.email.trim() && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v.email.trim())) throw new Error(`${v.email.trim()} is not an email address.`)
              if (trappers.some((t) => lower(t.username) === lower(v.username))) throw new Error(`There is a trapper with the username ${v.username.trim()} already.`)
              setTrappers((l) => [...l, { username: v.username.trim(), name: v.name.trim().replace(/\s+/g, ' '), affiliation: v.affiliation.trim(), email: v.email.trim() }])
            }} />
        )}
      </WizardStep>

      <WizardStep n={num(4)} action={status(4) === 'open' && <span className={ADDED}>{roles.length} added</span>} title="Their roles in the research project" optional="Optional · In Settings" status={status(4)} skipped={roles.length === 0} canEdit={canEdit} sealed={step === 9} onEdit={() => edit(4)} summary={summary(roles.map((r) => `${r.trapper} · ${roleName(r.role)}`), 'roles')} description="Optional. What each trapper is in the research project (principal investigator, contact, rights holder…), as it will appear in the published data.">
        {step === 4 && (people.length === 0
          ? <>
              <p className="rounded-xl border border-amber-600/40 bg-amber-50 dark:bg-amber-950/40 px-4 py-3 text-sm text-amber-700 dark:text-amber-300">There are no trappers to give a role to: add them in step {num(3)}.</p>
              <div className="mt-5 flex justify-end border-t border-zinc-200 dark:border-zinc-700 pt-4"><button type="button" className={btnPrimary} onClick={next}>Continue<span aria-hidden="true"> →</span></button></div>
            </>
          : (
            <SetupList noun="role" heading="Assigned roles" rows={roles.map((r) => ({ key: `${r.trapper} · ${roleName(r.role)}`, trapper: r.trapper, role: roleName(r.role) }))}
              onRemove={(k) => setRoles((l) => l.filter((r) => `${r.trapper} · ${roleName(r.role)}` !== k))} onContinue={next} onSkip={next}
              fields={[{ name: 'trapper', label: 'Trapper', type: 'select', initial: people[0], options: people.map((p) => ({ value: p, label: p })) }, { name: 'role', label: 'Role', type: 'select', initial: 'contributor', options: ROLES }]}
              onAdd={(v) => {
                if (roles.some((r) => r.trapper === v.trapper && r.role === v.role)) throw new Error(`${v.trapper} has that role already.`)
                setRoles((l) => [...l, { trapper: v.trapper, role: v.role }])
              }} />
          ))}
      </WizardStep>

      <WizardStep n={num(5)} action={status(5) === 'open' && <span className={ADDED}>{sites.length} added</span>} title="The locations" optional="Optional · From visits CSV or Settings" status={status(5)} skipped={sites.length === 0} canEdit={canEdit} sealed={step === 9} onEdit={() => edit(5)} summary={summary(sites.map((x) => x.id), 'locations')} description="Normally skipped: they are created from your visits file when you load it, or come from TRAPPER. No file is needed here. Add them now only if you want to: the places where the cameras are put up, with the ids of the field files.">
        {step === 5 && (
          <SetupList noun="location" columns={3} rows={sites.map((x) => ({ key: x.id, id: x.id, name: x.name, latitude: String(x.latitude), longitude: String(x.longitude), timezone: x.timezone, ignore_dst: x.ignoreDst ? 'Yes' : 'No' }))}
            onRemove={(k) => setSites((l) => l.filter((x) => x.id !== k))} onContinue={next} onSkip={next}
            trapper={trapperPk === null ? undefined : { url: trapperUrl, load: async () => (await api.trapperLocations(NO_CREDENTIALS, trapperPk)).results, entered: (id) => sites.some((x) => lower(x.id) === lower(id)), onImport: addTrapperSites }}
            fields={[
              { name: 'id', label: 'Location id', required: true, placeholder: 'DONA_0012', hint: 'Exactly as the field files write it: DONA_0012 and DONA_12 are two different locations.' },
              { name: 'name', label: 'Name', placeholder: 'Laguna del Sopetón' },
              { name: 'latitude', label: 'Latitude', required: true, type: 'number', placeholder: '37.0184' },
              { name: 'longitude', label: 'Longitude', required: true, type: 'number', placeholder: '-6.5492' },
              { name: 'timezone', label: 'Timezone', required: true, type: 'zone', initial: 'UTC' },
              { name: 'ignore_dst', label: 'The cameras here ignore summer time', column: 'Ignore DST', type: 'check', off: (v) => (isUtcZone(v.timezone) ? 'Summer time is not applied in UTC.' : null) },
            ]}
            onAdd={(v) => {
              const latitude = Number(v.latitude), longitude = Number(v.longitude)
              if (!(latitude >= -90 && latitude <= 90) || !(longitude >= -180 && longitude <= 180)) throw new Error('The coordinates must lie within −90 to 90 and −180 to 180.')
              if (!isValidTimezone(v.timezone.trim())) throw new Error(`${v.timezone.trim()} is not a known timezone (for example Europe/Madrid).`)
              if (sites.some((x) => lower(x.id) === lower(v.id))) throw new Error(`There is a location ${v.id.trim()} already.`)
              setSites((l) => [...l, { id: v.id.trim(), name: v.name.trim(), latitude, longitude, timezone: v.timezone.trim(), ignoreDst: v.ignore_dst === 'yes' && !isUtcZone(v.timezone) }])
            }} />
        )}
      </WizardStep>

      <WizardStep n={num(6)} action={status(6) === 'open' && <span className={ADDED}>{cameras.length} added</span>} title="The cameras" optional="Optional · From visits CSV or Settings" status={status(6)} skipped={cameras.length === 0} canEdit={canEdit} sealed={step === 9} onEdit={() => edit(6)} summary={summary(cameras.map((c) => c.label), 'cameras')} description="Normally skipped: they are created from your visits file when you load it. No file is needed here. Add them now only if you want to, with the names they have in the field.">
        {step === 6 && (
          <SetupList noun="camera" columns={3} rows={cameras.map((c) => ({ key: c.label, label: c.label, camera_id: c.a, camera_model: c.b }))} onRemove={(k) => setCameras((l) => l.filter((c) => c.label !== k))} onContinue={next} onSkip={next}
            fields={[{ name: 'label', label: 'Label', required: true, placeholder: 'CAM_01', hint: 'As the field files write it.' }, { name: 'camera_id', label: 'Serial number', placeholder: 'BX-84920' }, { name: 'camera_model', label: 'Model', placeholder: 'Browning Spec Ops Edge' }]}
            onAdd={(v) => {
              if (cameras.some((c) => lower(c.label) === lower(v.label))) throw new Error(`There is a camera called ${v.label.trim()} already.`)
              setCameras((l) => [...l, { label: v.label.trim(), a: v.camera_id.trim(), b: v.camera_model.trim() }])
            }} />
        )}
      </WizardStep>

      <WizardStep n={num(7)} action={status(7) === 'open' && <span className={ADDED}>{cards.length} added</span>} title="The SD cards" optional="Optional · From visits CSV or Settings" status={status(7)} skipped={cards.length === 0} canEdit={canEdit} sealed={step === 9} onEdit={() => edit(7)} summary={summary(cards.map((c) => c.label), 'SD cards')} description="Normally skipped: they are created from your visits file when you load it. No file is needed here. Add them now only if you want to, with the name written on each.">
        {step === 7 && (
          <SetupList noun="SD card" columns={3} rows={cards.map((c) => ({ key: c.label, label: c.label, brand: c.a, capacity: c.b }))} onRemove={(k) => setCards((l) => l.filter((c) => c.label !== k))} onContinue={next} continueLabel="Review" onSkip={next}
            fields={[{ name: 'label', label: 'Label', required: true, placeholder: '7b', hint: 'As it is written on the card: 7b and 7B are two cards.' }, { name: 'brand', label: 'Brand', placeholder: 'SanDisk Extreme' }, { name: 'capacity', label: 'Capacity', type: 'capacity', placeholder: '64' }]}
            onAdd={(v) => {
              if (cards.some((c) => lower(c.label) === lower(v.label))) throw new Error(`There is an SD card called ${v.label.trim()} already.`)
              setCards((l) => [...l, { label: v.label.trim(), a: v.brand.trim(), b: v.capacity.trim() }])
            }} />
        )}
      </WizardStep>

      {step >= 8 && (
        <WizardStep n={num(8)} title="Review" status={step === 8 ? 'open' : 'done'} canEdit={false} sealed onEdit={() => {}} summary="What was going to be done was done." description="Check what is going to be created. Nothing is created until you confirm.">
          {step === 8 && (
            <div className="space-y-4">
              <section aria-label="What is going to be done" className={CARD}>
                <h6 className={HEAD}>{BOOK}What is going to be done</h6>
                <table aria-label="Plan" className="w-full text-sm">
                  <tbody>
                    {plan.map(([label, value]) => (
                      <tr key={label} className="border-b border-zinc-200 dark:border-zinc-700 last:border-b-0">
                        <th scope="row" className="py-2 pr-4 text-left font-medium text-zinc-500 dark:text-zinc-400">{label}</th>
                        <td className="py-2 font-mono text-zinc-900 dark:text-zinc-100">{value}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                <p className="mt-3 text-xs text-zinc-500 dark:text-zinc-400">What is kept already is left as it is. <span className="font-mono">{code}</span> becomes the default research project.</p>
              </section>
              <div role="status" className="flex items-start gap-4 rounded-2xl border border-sky-300 dark:border-sky-900/60 bg-sky-50 dark:bg-sky-950/30 px-6 py-5 text-sky-900 dark:text-sky-200">
                <span className="mt-0.5 text-sky-500"><Glyph className="h-6 w-6"><circle cx="12" cy="12" r="9" /><path d="M12 11v5M12 8h.01" /></Glyph></span>
                <div>
                  <p className="text-lg font-semibold">Nothing is created until you confirm</p>
                  <p className="text-base leading-relaxed">Do you want to create <strong>{code}</strong> in <span className="font-mono">{chosenDir}</span>?</p>
                </div>
              </div>
              {linked && serverRead === 'failed' && (
                <div className="flex flex-wrap items-center gap-3">
                  <p role="alert" className="text-sm text-red-600 dark:text-red-400">The settings could not be read, so it is not known that the TRAPPER server is still the same.</p>
                  <button type="button" className={btnOutline} onClick={() => settingsChanged.current()}>Try again</button>
                </div>
              )}
              <div className="flex items-center justify-between gap-3">
                <button type="button" className={`${btnOutline} flex items-center gap-2 !h-14 !px-6 text-lg`} disabled={applying} onClick={() => setStep(optional ? 7 : folderStep ? 2 : 1)}>
                  <Glyph className="h-5 w-5"><path d="M19 12H5M11 6l-6 6 6 6" /></Glyph>Back
                </button>
                <button type="button" className={`${btnPrimary} flex items-center gap-2 !h-14 !px-6 text-lg`} disabled={applying || (linked && serverRead !== 'known')} aria-busy={applying} onClick={() => void apply()}>
                  {applying
                    ? <span aria-hidden="true" className="h-5 w-5 rounded-full border-2 border-white/40 border-t-white animate-spin motion-reduce:animate-none" />
                    : <Glyph className="h-5 w-5"><path d="M5 3h11l4 4v13a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1z" /><path d="M8 3v5h7V3M7 21v-7h10v7" /></Glyph>}
                  {applying ? 'Creating…' : 'Create it'}
                </button>
              </div>
            </div>
          )}
        </WizardStep>
      )}

      {step === 9 && result && (
        <WizardStep n={num(9)} title="Done" status="open" canEdit={false} onEdit={() => {}} description="What was saved, and what to do next.">
          <div className="space-y-4">
            {result.project.problems.length === 0 ? (
              <div role="status" className="rounded-xl border border-emerald-300 dark:border-emerald-900 bg-emerald-50 dark:bg-emerald-950/40 px-6 py-4 text-emerald-900 dark:text-emerald-100">
                <p className="text-lg font-semibold">{problems.length === 0 ? 'The initial setup is done' : 'The initial setup is done, with some problems'}</p>
                <p className="text-sm text-emerald-800/90 dark:text-emerald-200/80"><strong className="font-mono">{result.code}</strong> is set up. Anything else is added or changed in Settings › Entities.</p>
              </div>
            ) : (
              <div role="alert" className="rounded-xl border border-red-300 dark:border-red-900 bg-red-50 dark:bg-red-950/40 px-6 py-4 text-red-900 dark:text-red-100">
                <p className="text-lg font-semibold">The research project could not be kept</p>
                <p className="text-sm">{result.project.problems[0]} Nothing else was done.</p>
              </div>
            )}

            <section aria-label="What was saved" className={CARD}>
              <h6 className={HEAD}>{BOOK}What was saved</h6>
              <table aria-label="Summary" className="w-full text-sm">
                <tbody>
                  {lines.map(([label, value]) => (
                    <tr key={label} className="border-b border-zinc-200 dark:border-zinc-700 last:border-b-0">
                      <th scope="row" className="py-2 pr-4 text-left font-medium text-zinc-500 dark:text-zinc-400">{label}</th>
                      <td className="py-2 font-mono text-zinc-900 dark:text-zinc-100">{value}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {problems.length > 0 && result.project.problems.length === 0 && (
                <ul aria-label="Problems" className="mt-3 list-disc pl-5 text-sm text-amber-700 dark:text-amber-400">{problems.map((p) => <li key={p}>{p}</li>)}</ul>
              )}
            </section>

            {result.project.problems.length === 0 && (
              <div role="group" aria-label="What next">
                <section aria-label="Next" className={CARD}>
                  <h6 className={HEAD}>
                    <svg aria-hidden="true" viewBox="0 0 24 24" className="h-5 w-5 fill-none stroke-sky-400" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M5 12h14M13 6l6 6-6 6" /></svg>
                    Next
                  </h6>
                  <p className="mb-4 text-sm text-zinc-600 dark:text-zinc-300">Register the visits: load them from a file (your field history, or a download of Epicollect) or one by hand.</p>
                  {onRegisterVisit && <button type="button" className={BIG} onClick={onRegisterVisit}>Register the visits</button>}
                </section>
                <div className="mt-4 flex flex-wrap items-center gap-x-6 gap-y-2 text-sm text-zinc-500 dark:text-zinc-400">
                  <span>Or go back to</span>
                  <button type="button" aria-label="Back to Utilities" className="text-zinc-800 dark:text-zinc-200 hover:text-blue-600 dark:hover:text-blue-400" onClick={onBack}><span aria-hidden="true">← </span>Utilities</button>
                  {onMainMenu && <button type="button" aria-label="Back to the main menu" className="text-zinc-800 dark:text-zinc-200 hover:text-blue-600 dark:hover:text-blue-400" onClick={onMainMenu}><span aria-hidden="true">← </span>Main menu</button>}
                </div>
              </div>
            )}
            {result.project.problems.length > 0 && <div><button type="button" className={btnOutline} onClick={() => { setResult(null); setStep(8) }}>Back to the review</button></div>}
          </div>
        </WizardStep>
      )}
    </div>
  )
}
