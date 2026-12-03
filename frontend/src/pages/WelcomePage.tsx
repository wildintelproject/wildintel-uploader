import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import { working } from '../researchProjects'
import type { LocalResearchProject } from '../types'
import { DEFAULT_PROJECT_CHANGED } from '../components/DefaultResearchProject'
import { APP_NAME } from '../appName'
import { WildintelWordmark } from '../components/WildintelMark'
import { WEBSITE_URL } from '../components/Footer'

interface Props {
  /** Goes on with what there is: the menu, or the runs that were left unfinished. */
  onStart: () => void
  /** Starts a research project: the initial setup. */
  onNewProject: () => void
}

/** What the application gives, in four points: each with its tick. */
const POINTS = [
  { title: 'Validated', description: 'Corrupted files, duplicates, EXIF, dates and times and SD cards checked against the field data' },
  { title: 'Traceable', description: 'Each deployment sealed with the checks it passed and a SHA-256 fingerprint of every image' },
  { title: 'Standard', description: 'Deployments described with the Camtrap DP fields, all times in UTC' },
  { title: 'Organized', description: 'Hierarchically: research project › collection › deployment' },
]

/** Where the app stands: the Trapper it is connected to, the research project that comes filled in and the research projects there are — none until it is known,
 * and an empty failure when it cannot be told. */
function useStanding() {
  const [host, setHost] = useState<string | null>(null)
  const [project, setProject] = useState<string | null>(null)
  const [projects, setProjects] = useState<LocalResearchProject[] | 'unknown' | null>(null)
  useEffect(() => {
    let alive = true
    Promise.resolve().then(() => api.listResearchProjects()).then((r) => { if (alive) setProjects(r.results) }).catch(() => { if (alive) setProjects('unknown') })
    Promise.resolve().then(() => api.getSettings()).then((s) => { if (alive) setProject(s?.GENERAL?.default_research_project?.trim() || null) }).catch(() => {})
    Promise.resolve().then(() => api.trapperTestConnection({})).then(async () => {
      const cfg = await api.trapperGetConfig()
      if (alive && cfg.base_url) setHost(new URL(cfg.base_url).host)
    }).catch(() => {})
    return () => { alive = false }
  }, [])
  return { host, project, setProject, projects }
}

export default function WelcomePage({ onStart, onNewProject }: Props) {
  const { host, project, setProject, projects } = useStanding()
  const [open, setOpen] = useState(false)
  const [error, setError] = useState<string | null>(null)
  // the tick that says the page is not shown again: kept in the settings (General), where it is turned on again
  const [hide, setHide] = useState(false)
  const [hideError, setHideError] = useState<string | null>(null)
  async function hideNextTime(hidden: boolean) {
    setHideError(null); setHide(hidden)
    try { await api.setShowWelcome(!hidden) } catch (e) { setHide(!hidden); setHideError(e instanceof Error ? e.message : 'The setting could not be saved.') }
  }
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!open) return
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent) { if (e.key === 'Escape') setOpen(false); return }
      if (box.current && !box.current.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', close); document.addEventListener('keydown', close)
    return () => { document.removeEventListener('mousedown', close); document.removeEventListener('keydown', close) }
  }, [open])
  /** Picks the research project to go on with: it is the default one from then on, as in the header. */
  async function choose(acronym: string) {
    setError(null)
    if (acronym.toLowerCase() !== (project ?? '').toLowerCase()) {
      try { await api.setDefaultResearchProject(acronym) } catch (e) { setError(e instanceof Error ? e.message : 'The research project could not be changed.'); return }
      setProject(acronym)
      window.dispatchEvent(new Event(DEFAULT_PROJECT_CHANGED))
    }
    setOpen(false)
  }
  const arrow = (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path d="M5 12h14M13 6l6 6-6 6" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
  const primary = 'px-6 py-2.5 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors text-base flex items-center gap-2'
  return (
    <div className="mx-auto max-w-[1100px] px-4 py-10 flex flex-col items-center" style={{ minHeight: 'calc(100vh - 56px)' }}>
      <img src="/logo.svg" alt="" aria-hidden="true" width={64} height={64} className="mb-3 h-16 w-16 rounded-2xl" />
      <h1 className="text-2xl font-bold mb-2 text-center">{APP_NAME}</h1>
      <a href={WEBSITE_URL} target="_blank" rel="noopener noreferrer" title="WildINTEL website"
         className="mb-5 flex items-center gap-3 text-sm text-zinc-500 dark:text-zinc-400 no-underline hover:text-zinc-900 dark:hover:text-zinc-100 transition-colors">
        <span>A tool of the</span><WildintelWordmark size={20} /><span>project</span>
      </a>
      <p className="mb-8 max-w-[760px] text-center text-base leading-relaxed text-zinc-500 dark:text-zinc-400">
        From the field to a curated, standard dataset: field data and camera-trap images checked, curated and organized into deployments described in{' '}
        <strong className="font-semibold text-zinc-900 dark:text-zinc-100">Camtrap DP</strong>, ready for the remote repository (e.g. TRAPPER).
      </p>
      <ul className="grid w-full list-none grid-cols-1 gap-x-8 gap-y-5 p-0 m-0 text-left sm:grid-cols-2 lg:grid-cols-4">
        {POINTS.map((t) => (
          <li key={t.title} className="flex items-start gap-3 text-sm text-zinc-500 dark:text-zinc-400">
            <span aria-hidden="true" className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full border border-zinc-300 dark:border-zinc-600 text-zinc-500 dark:text-zinc-400">
              <svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5" /></svg>
            </span>
            <span><strong className="block font-semibold text-zinc-900 dark:text-zinc-100">{t.title}</strong>{t.description}</span>
          </li>
        ))}
      </ul>
      <div className="mt-8 flex min-h-[2.75rem] flex-wrap items-start justify-center gap-4">
        {projects === null ? null : projects !== 'unknown' && projects.length > 0 ? (
          <>
            {/* there is a research project: to go on with it — or with another, picked from the list — and to start a new one */}
            <div ref={box} className="relative">
              <div className="flex items-stretch rounded-xl bg-blue-600 text-white">
                <button type="button" aria-label={project ? `Continue with ${project}` : 'Continue'} className="flex items-center gap-2 rounded-l-xl px-6 py-3 text-base font-medium transition-colors hover:bg-blue-700" onClick={onStart}>
                  {project ? `Continue with ${project}` : 'Continue'}{arrow}
                </button>
                <span aria-hidden="true" className="my-2 w-px bg-white/30" />
                <button type="button" aria-haspopup="listbox" aria-expanded={open} aria-label="Pick the research project" title="Pick the research project" className="flex items-center rounded-r-xl px-4 transition-colors hover:bg-blue-700" onClick={() => setOpen((o) => !o)}>
                  <svg aria-hidden="true" viewBox="0 0 24 24" className="h-5 w-5 fill-none stroke-current" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M6 9l6 6 6-6" /></svg>
                </button>
              </div>
              {open && (
                <ul role="listbox" aria-label="Research projects" className="absolute left-0 z-30 mt-2 min-w-[20rem] overflow-hidden rounded-xl border border-zinc-300 dark:border-zinc-600 bg-white dark:bg-zinc-900 p-1.5 text-left shadow-xl">
                  {working(projects, project).map((p) => {
                    const selected = p.acronym.toLowerCase() === (project ?? '').toLowerCase()
                    return (
                      <li key={p.acronym} role="option" aria-selected={selected} tabIndex={0} onClick={() => void choose(p.acronym)}
                          onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); void choose(p.acronym) } }}
                          className={`flex cursor-pointer items-center gap-3 rounded-lg px-3 py-3 text-base hover:bg-zinc-100 dark:hover:bg-zinc-800 ${selected ? 'bg-sky-50 dark:bg-sky-950/40' : ''}`}>
                        <span aria-hidden="true" className="w-4 text-sky-500">{selected ? '✓' : ''}</span>
                        <span className="font-semibold text-zinc-900 dark:text-zinc-100">{p.acronym}</span>
                        {selected
                          ? <span className="ml-auto rounded-full bg-zinc-200 dark:bg-zinc-700 px-3 py-0.5 text-sm text-zinc-600 dark:text-zinc-300">Default</span>
                          : <span className="ml-auto truncate pl-6 text-sm text-zinc-500 dark:text-zinc-400">{p.name}</span>}
                      </li>
                    )
                  })}
                  {error && <li role="alert" className="px-3 py-2 text-sm text-red-600 dark:text-red-400">{error}</li>}
                </ul>
              )}
            </div>
            <button type="button" className="flex items-center gap-2 rounded-xl border border-zinc-300 dark:border-zinc-600 px-6 py-3 text-base text-zinc-800 dark:text-zinc-100 transition-colors hover:bg-zinc-100 dark:hover:bg-zinc-800" onClick={onNewProject}>
              <svg aria-hidden="true" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M12 5v14M5 12h14" /></svg>Create a new research project
            </button>
          </>
        ) : (
          // none: there is nothing to work on, so the first thing is the initial setup — and when it cannot be told, the app finds out
          <button type="button" className={primary} onClick={projects !== 'unknown' ? onNewProject : onStart}>Get started{arrow}</button>
        )}
      </div>
      {/* a tick, to open the next times on what comes after this page */}
      <label className="mt-6 flex cursor-pointer items-center gap-2 text-sm text-zinc-600 dark:text-zinc-400">
        <input type="checkbox" checked={hide} onChange={(e) => void hideNextTime(e.target.checked)} className="h-4 w-4 rounded border-zinc-400" />
        Do not show this page again
      </label>
      {hideError && <p role="alert" className="mt-1 text-xs text-red-600 dark:text-red-400">{hideError}</p>}
      {(host || project) && (
        <p role="status" className="mt-6 inline-flex items-center gap-2 rounded-full border border-zinc-200 dark:border-zinc-800 px-4 py-1.5 text-xs text-zinc-600 dark:text-zinc-400">
          {host && <><span aria-hidden="true" className="w-1.5 h-1.5 rounded-full bg-emerald-500" />Connected to {host}</>}
          {host && project && <span aria-hidden="true">·</span>}
          {project && <>Default project {project}</>}
        </p>
      )}
    </div>
  )
}
