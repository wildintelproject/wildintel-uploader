import type { ReactNode } from 'react'
import { TrailProvider, useCurrentTrail } from '../components/Trail'
import type { ComponentProps } from 'react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { api } from '../api'
import ImportSessionPage, { matchLocation } from './ImportSessionPage'
import { readImportDraft, writeImportDraft } from '../importDraft'
import { EMPTY_DEPLOYMENT_FIELDS, EMPTY_RESEARCH_PROJECT } from '../types'
import type { LocalLocation, LocalResearchProject, SessionScan } from '../types'
import { APP_SETTINGS } from '../test/fixtures'

/** Picks an option of a select by typing part of it in its filter, as the user does. */
async function choose(name: string, text: string) {
  await userEvent.click(screen.getByRole('combobox', { name }))
  await userEvent.type(screen.getByRole('textbox', { name: `Filter ${name}` }), text)
  await userEvent.click(screen.getAllByRole('option').find((o) => (o.getAttribute('data-title') ?? '').startsWith(text))!)
}

/** What a select offers — the title of each option —, with nothing typed; and closed again. */
async function optionsOf(name: string) {
  await userEvent.click(screen.getByRole('combobox', { name }))
  const options = screen.getAllByRole('option').map((o) => o.getAttribute('data-title'))
  await userEvent.click(screen.getByRole('combobox', { name }))
  return options
}

vi.mock('../api', () => ({
  api: {
    getSettings: vi.fn(), exiftoolStatus: vi.fn(), browseFolder: vi.fn(), scanSession: vi.fn(), scanFolder: vi.fn(), guessDetails: vi.fn(), validateImages: vi.fn(),
    listResearchProjects: vi.fn(), saveResearchProject: vi.fn(), listLocalLocations: vi.fn(), saveLocalLocation: vi.fn(),
    validateDeployment: vi.fn(), previousDeployments: vi.fn(), existingDeployments: vi.fn(), collectionPath: vi.fn(), preprocess: vi.fn(), consolidate: vi.fn(), openFolder: vi.fn(),
    trapperGetConfig: vi.fn(), trapperTestConnection: vi.fn(), trapperResearchProjects: vi.fn(), nextRevision: vi.fn(), epicollectEntriesBatch: vi.fn(),
    closedVisits: vi.fn(), linkVisit: vi.fn(), timefixTimeline: vi.fn(),
  },
}))

const mockedApi = vi.mocked(api)

const COLLECTION = '/home/me/Documents/wildintel-uploader/collections/DONA/R0003'
const DONA: LocalResearchProject = { ...EMPTY_RESEARCH_PROJECT, name: 'Doñana', acronym: 'DONA', trapper_pk: 2 }
const loc = (id: string, over: Partial<LocalLocation> = {}): LocalLocation => ({
  location_id: id, name: null, timezone: 'Europe/Madrid', latitude: 37, longitude: -6.5, coordinate_uncertainty: null, trapper_pk: null, ...over,
})

// What each folder's images say of their dates and camera, by path — the scan only counts, they are read when the details are asked for.
const IMAGES_SAY = new Map<string, { start: string | null; end: string | null; camera: string | null }>()
const scanned = (name: string, images: number, start: string | null, end: string | null) => {
  IMAGES_SAY.set(`/s/${name}`, { start, end, camera: images ? 'Reconyx HC600' : null })
  return {
    name, path: `/s/${name}`, file_count: images, image_count: images, start_date: null as string | null, end_date: null as string | null,
    warnings: [] as string[], from_timestamp_log: false, log_deployment_id: null as string | null,
  }
}

const SCAN: SessionScan = {
  deployments: [
    scanned('DONA_01', 10, '2024-09-04T13:10:00', '2024-11-04T14:28:00'),
    scanned('DONA_02', 5, '2024-09-05T09:00:00', '2024-11-05T10:00:00'),
    scanned('EMPTY', 0, null, null),
  ],
  loose_files: 0, warnings: [], timestamp_log: null,
}

/** The closed visits of the project: a deployment is always of one of them, so the page has them from the start. */
const stored = (over: Record<string, unknown>) => ({
  location_id: 'DONA_01', session: 'R0002', date: '2026-08-05', time: '08:14:05', actions: ['Revision'], trappers: 'Ana', camera_status: null, battery_status: null, card_status: null,
  num_photos: null, sd: 'A13', date_time_ok: null, latitude: null, longitude: null, camera_id: 'P800', camera_model: 'Reconyx HC600', ...over,
}) as never
const CLOSED = [
  { visit: stored({}), end: stored({ session: 'R0003', date: '2026-10-02', num_photos: 10 }) },
  { visit: stored({ location_id: 'DONA_02', time: '09:30:00', sd: 'B2' }), end: stored({ location_id: 'DONA_02', session: 'R0003', date: '2026-10-02', time: '10:00:00', num_photos: 300 }) },
  { visit: stored({ session: 'R0001', date: '2026-06-10' }), end: stored({ session: 'R0002', date: '2026-08-05', num_photos: 50 }) },
]

/** The visits of the third revision that were collected in the fourth: what a deployment of R0003 is of. */
const REVISION_3 = [
  { visit: stored({ session: 'R0003', date: '2026-10-02', time: '08:00:00' }), end: stored({ session: 'R0004', date: '2026-11-02', num_photos: 10 }) },
  { visit: stored({ session: 'R0003', date: '2026-10-02', time: '09:30:00', location_id: 'DONA_02', sd: 'B2' }), end: stored({ session: 'R0004', date: '2026-11-02', time: '10:00:00', location_id: 'DONA_02', num_photos: 5 }) },
]

beforeEach(() => {
  window.localStorage.clear()
  vi.clearAllMocks()
  pageProps = {}
  mockedApi.getSettings.mockResolvedValue(APP_SETTINGS)
  mockedApi.exiftoolStatus.mockResolvedValue({ available: true, path: '/usr/bin/exiftool' })
  mockedApi.browseFolder.mockResolvedValue({ path: '/s' })
  mockedApi.scanSession.mockResolvedValue(SCAN)
  mockedApi.guessDetails.mockImplementation(async (path) => {
    const says = IMAGES_SAY.get(path)
    return { start_date: says?.start ?? null, end_date: says?.end ?? null, camera_model: says?.camera ?? null, camera_id: null, warnings: [] }
  })
  mockedApi.validateImages.mockResolvedValue({ checked_count: 10, corrupted: [] })
  mockedApi.listResearchProjects.mockResolvedValue({ results: [DONA] })
  mockedApi.listLocalLocations.mockResolvedValue({ results: [loc('DONA_01'), loc('DONA_02')] })
  mockedApi.validateDeployment.mockResolvedValue({ checked_count: 10, out_of_range: [], deployment_id: { ok: true, message: 'fine' }, sd_card: { ok: true, message: 'fine' } })
  mockedApi.collectionPath.mockResolvedValue({ path: COLLECTION, collection: 'R0003', exists: false, name: null })
  mockedApi.preprocess.mockImplementation(async (_s, _d, _n, deployment, _p, onEvent) => {
    onEvent({ type: 'done', dest_dir: `${COLLECTION}/${deployment.deployment_id}`, processed: 1, skipped: 0 })
  })
  mockedApi.consolidate.mockImplementation(async (_s, _d, deployment, onEvent) => {
    onEvent({ type: 'done', dest_dir: `${COLLECTION}/${deployment.deployment_id}`, sealed: true })
  })
  mockedApi.openFolder.mockResolvedValue({ opened: COLLECTION })
  mockedApi.trapperGetConfig.mockResolvedValue({ base_url: 'https://trapper.example.org', user_name: 'alice@example.org', has_password: true })
  mockedApi.existingDeployments.mockResolvedValue({ results: {} })
  mockedApi.nextRevision.mockRejectedValue(new Error('no suggestion'))  // the revision stays to be typed, unless a test says otherwise
  mockedApi.previousDeployments.mockResolvedValue({ results: {} })
  mockedApi.closedVisits.mockResolvedValue({ results: REVISION_3 })  // the project has closed visits: a deployment is always of one — here, the ones of the third revision
  mockedApi.linkVisit.mockResolvedValue({} as never)
})

/** The path the header of the application would say (see Trail). */
function Path() {
  return <p data-testid="path">{useCurrentTrail()?.steps.map((s) => s.label).join(' › ')}</p>
}
const Header = ({ children }: { children: ReactNode }) => <TrailProvider><Path />{children}</TrailProvider>

// Props the page is rendered with — reset for every test.
let pageProps: ComponentProps<typeof ImportSessionPage> = {}

async function scanSession() {
  render(<ImportSessionPage {...pageProps} />, { wrapper: Header })
  await pickProject() // the origin comes first
  // the latest revision is picked, with all its visits ticked, once they are read
  await waitFor(() => expect(screen.getByRole('button', { name: /Continue to the images/ })).toBeEnabled())
  await userEvent.click(screen.getByRole('button', { name: /Continue to the images/ }))
  await userEvent.click(await screen.findByRole('button', { name: 'Browse…' }))
  await screen.findByDisplayValue('/s')
  await userEvent.click(screen.getByRole('button', { name: 'Scan' }))
  await screen.findByRole('checkbox', { name: 'DONA_01' })
}

/** From the checks on: the dates of the images must fit by default, so they are run before going on. */
const nextFromChecks = async () => {
  if ((screen.getByRole('button', { name: 'Continue' }) as HTMLButtonElement).disabled) {
    await userEvent.click(screen.getByRole('button', { name: 'Run checks' }))
    await waitFor(() => expect(screen.getByRole('button', { name: 'Continue' })).toBeEnabled())
  }
  await userEvent.click(screen.getByRole('button', { name: 'Continue' }))
}
const next = () => userEvent.click(screen.getByRole('button', { name: 'Continue' }))

/** How strict a check is — one of the radio buttons of its row: Skip, Warn or Must pass. */
const chooseStrictness = (check: string, choice: 'Skip' | 'Warn' | 'Must pass') =>
  userEvent.click(within(screen.getByRole('radiogroup', { name: `How strict: ${check}` })).getByRole('radio', { name: choice }))

/** From the folder's step to the choosing of the checks. */
const toChecksSubstep = async () => {
  await scanSession()
  await userEvent.click(screen.getByRole('button', { name: /Continue to the checks/ }))
  await screen.findByText('Choose the checks')
}
// the visits give the location: there is no step of where they were taken, and the dates are there at once
const toDetailsSubstep = async () => { const go = screen.queryByRole('button', { name: /Continue to the details/ }); if (go) await userEvent.click(go) }

async function pickProject() {
  await userEvent.click(await screen.findByLabelText('Research project'))
  await userEvent.click(await screen.findByRole('option', { name: 'DONA — Doñana' }))
}

/** The visit of each folder: the one of the location its name says, which is linked by itself — there is nothing to assign. */
const assignLocations = async () => {
  await waitFor(() => expect(screen.queryByRole('button', { name: /^Assign \d+$/ })).not.toBeInTheDocument())
}

async function toOrigin() {
  await scanSession()
  await next() // images → dates, where the locations of the folders are
  await assignLocations()
}

/** The step "More details": the camera, the site and the notes of each deployment, after their dates. */
const toMoreDetailsSubstep = () => userEvent.click(screen.getByRole('button', { name: 'Continue to more details' }))
/** Opens a deployment's details in that step — and one of their sections, when given. */
const openMore = async (name: string, section?: RegExp) => {
  const header = screen.getByRole('button', { name: new RegExp(`(Open|Close) the details of ${name}$`) })
  if (header.getAttribute('aria-expanded') === 'false') await userEvent.click(header)
  if (section) {
    const card = screen.getByRole('button', { name: section })
    if (card.getAttribute('aria-expanded') === 'false') await userEvent.click(card)
  }
}

async function toDetails() {
  await toOrigin()
  await toDetailsSubstep()
  // the revision is the visits': R0003 here — it is not asked
  await screen.findAllByText(/R0003-DONA_01/)
}

async function toMoreDetails() {
  await toDetails()
  await toMoreDetailsSubstep()
}

/** Prepares the deployments, goes on from their results to the review, and saves them — as the user does. */
async function prepareAndSave(count = 2) {
  await userEvent.click(await screen.findByRole('button', { name: `Prepare ${count} deployments` }))
  await userEvent.click(await screen.findByRole('button', { name: 'Continue to review and save' }))
  await userEvent.click(screen.getByRole('button', { name: `Save ${count} deployments to my collection` }))
}

describe('matchLocation', () => {
  const locations = [loc('DONA_01'), loc('DONA_02')]
  it('finds the location a folder is named after', () => {
    expect(matchLocation('dona_01', locations)?.location_id).toBe('DONA_01')
    expect(matchLocation('R0003-DONA_02 (copy)', locations)?.location_id).toBe('DONA_02')
  })
  it('finds none when it is not clear', () => {
    expect(matchLocation('SITE', locations)).toBeUndefined()
    expect(matchLocation('DONA_01 and DONA_02', locations)).toBeUndefined()
  })
})

describe('ImportSessionPage', () => {
  it('lists the session’s subfolders, leaving out the ones with no images', async () => {
    await scanSession()

    expect(screen.getByRole('checkbox', { name: 'DONA_01' })).toBeChecked()
    expect(screen.getByRole('checkbox', { name: 'DONA_02' })).toBeChecked()
    expect(screen.getByRole('checkbox', { name: 'EMPTY' })).not.toBeChecked()
    expect(mockedApi.scanSession).toHaveBeenCalledWith('/s')
  })

  it('cannot go on with no subfolder ticked', async () => {
    await scanSession()
    await userEvent.click(screen.getByRole('checkbox', { name: 'DONA_01' }))
    await userEvent.click(screen.getByRole('checkbox', { name: 'DONA_02' }))

    expect(screen.getByRole('button', { name: 'Continue' })).toBeDisabled()
  })

  it('shows why a folder cannot be scanned', async () => {
    mockedApi.scanSession.mockRejectedValue(new Error('This folder has no subfolders'))
    render(<ImportSessionPage />)
    await pickProject()
    await userEvent.click(screen.getByRole('button', { name: /Continue to the images/ }))
    await userEvent.type(await screen.findByLabelText('Folder path'), '/empty')
    await userEvent.click(screen.getByRole('button', { name: 'Scan' }))

    expect(await screen.findByText(/no subfolders/)).toBeInTheDocument()
  })

  it('checks every deployment as a unit, and leaves out of the next steps the one that fails a check set to Must pass', async () => {
    mockedApi.validateImages.mockImplementation(async (path) => ({ checked_count: 5, corrupted: path === '/s/DONA_02' ? [{ path: 'bad.jpg', error: 'truncated' }] : [] }))
    await toChecksSubstep()
    await chooseStrictness('Corrupted images', 'Must pass')
    expect(screen.getByRole('button', { name: 'Continue' })).toBeDisabled() // not checked yet: nothing is known to be free of errors
    await userEvent.click(screen.getByRole('button', { name: 'Run checks' }))

    await screen.findByText(/1 corrupted image/)
    expect(mockedApi.validateImages.mock.calls.map((c) => c[0])).toEqual(['/s/DONA_01', '/s/DONA_02'])
    expect(mockedApi.validateImages.mock.calls.map((c) => c[2])).toEqual(['DONA', 'DONA'])   // the images are also looked for in what the research project already has
    expect(screen.getByText(/1 folder fails a check set to Must pass/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /^(Open|Close) DONA_02$/ }).closest('tr')).toHaveTextContent('left out')
    await userEvent.click(screen.getByRole('button', { name: 'Continue with 1 folder' }))
    await toDetailsSubstep()
    expect(await screen.findByRole('group', { name: 'Dates of DONA_01' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'DONA_02' })).not.toBeInTheDocument()
  })

  it('cannot go on when every deployment fails a required check', async () => {
    mockedApi.validateImages.mockResolvedValue({ checked_count: 5, corrupted: [{ path: 'bad.jpg', error: 'truncated' }] })
    await toChecksSubstep()
    await chooseStrictness('Corrupted images', 'Must pass')
    await userEvent.click(screen.getByRole('button', { name: 'Run checks' }))

    await screen.findByText(/No deployment is free of errors/)
    expect(screen.getByRole('button', { name: 'Continue' })).toBeDisabled()
  })

  it('lets a check be skipped, warned about or required — and a required one holds back until it has passed', async () => {
    await toChecksSubstep()
    await chooseStrictness('Corrupted images', 'Must pass')
    expect(screen.getByRole('button', { name: 'Continue' })).toBeDisabled() // not run yet
    await chooseStrictness('Corrupted images', 'Skip') // skipped, so no longer required
    expect(screen.getByRole('button', { name: 'Continue' })).toBeEnabled()
    await userEvent.click(screen.getByRole('button', { name: 'Run checks' }))

    await waitFor(() => expect(mockedApi.validateImages).toHaveBeenCalledTimes(2))
    expect(mockedApi.validateImages.mock.calls[0][1]).not.toContain('corrupted')
  })

  it('leaves out the folders with problems with one click, and goes on with the rest', async () => {
    mockedApi.validateImages.mockImplementation(async (path) => ({ checked_count: 5, corrupted: path === '/s/DONA_02' ? [{ path: 'bad.jpg', error: 'truncated' }] : [] }))
    await toChecksSubstep()
    await userEvent.click(screen.getByRole('button', { name: 'Run checks' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Leave them out' }))

    expect(screen.getByRole('button', { name: 'Continue with 1 folder' })).toBeEnabled()
    await userEvent.click(screen.getByRole('button', { name: 'Continue with 1 folder' }))
    await toDetailsSubstep()
    expect(screen.queryByRole('button', { name: 'DONA_02' })).not.toBeInTheDocument()
  })

  it('counts the deployments that failed each check in the results', async () => {
    mockedApi.validateImages.mockImplementation(async (path) => ({ checked_count: 5, corrupted: path === '/s/DONA_02' ? [{ path: 'bad.jpg', error: 'truncated' }] : [] }))
    await toChecksSubstep()
    await userEvent.click(screen.getByRole('button', { name: 'Run checks' }))

    expect(await screen.findByText(/1 check found problems in 1 of 2 folders/)).toBeInTheDocument()
    expect(screen.getByLabelText('Summary')).toHaveTextContent('Folders passed')
    await userEvent.click(screen.getByRole('tab', { name: 'By check' }))
    expect(screen.getByText('1 folder')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Continue with 2 folders' })).toBeEnabled() // none is required
  })

  describe('the research project', () => {
    async function openOrigin() {
      render(<ImportSessionPage {...pageProps} />)
      await screen.findByLabelText('Research project')
    }

    it('is picked from a list that filters as you type, like in Import deployment, and can be cleared', async () => {
      mockedApi.listResearchProjects.mockResolvedValue({ results: [DONA, { ...DONA, name: 'Tatra', acronym: 'TATR' }] })
      await openOrigin()
      await userEvent.type(screen.getByLabelText('Research project'), 'tat')

      expect(screen.queryByRole('option', { name: 'DONA — Doñana' })).not.toBeInTheDocument()
      await userEvent.click(screen.getByRole('option', { name: 'TATR — Tatra' }))
      await waitFor(() => expect(screen.getByRole('button', { name: /Continue to the images/ })).toBeEnabled())   // its visits are read, and the latest revision is ticked
      await userEvent.click(screen.getByRole('button', { name: 'Clear research project' }))
      expect(screen.getByRole('button', { name: /Continue to the images/ })).toBeDisabled()
    })

    it('says there is none yet, and offers to add the first one', async () => {
      mockedApi.listResearchProjects.mockResolvedValue({ results: [] })
      await openOrigin()

      expect(screen.getByText(/has no research projects yet — add the first one/)).toBeInTheDocument()
      expect(screen.getByRole('button', { name: /Add a new research project/ })).toBeInTheDocument()
    })

    it('adds one by hand with Trapper’s own fields, and picks it', async () => {
      mockedApi.listResearchProjects.mockResolvedValue({ results: [] })
      mockedApi.saveResearchProject.mockImplementation(async (p) => p)
      await openOrigin()
      await userEvent.click(screen.getByRole('button', { name: /Add a new research project/ }))
      await userEvent.click(screen.getByRole('button', { name: /By hand/ }))
      fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Doñana' } })
      fireEvent.change(screen.getByLabelText('Acronym'), { target: { value: 'DONA' } })
      fireEvent.change(screen.getByLabelText('Event interval'), { target: { value: '120' } })
      expect(screen.getByLabelText('Sampling design')).toBeInTheDocument()
      expect(screen.getByLabelText('Keywords')).toBeInTheDocument()
      await userEvent.click(screen.getByRole('button', { name: 'Save research project' }))

      await waitFor(() => expect(mockedApi.saveResearchProject).toHaveBeenCalledWith(expect.objectContaining({ name: 'Doñana', acronym: 'DONA', event_interval: 120, trapper_pk: null })))
      expect(await screen.findByLabelText('Research project')).toHaveValue('DONA — Doñana')
      await waitFor(() => expect(screen.getByRole('button', { name: /Continue to the images/ })).toBeEnabled())
    })

    it('adds the ones ticked in Trapper, and picks the first', async () => {
      mockedApi.listResearchProjects.mockResolvedValue({ results: [] })
      mockedApi.trapperTestConnection.mockResolvedValue({ ok: true, research_projects_count: 2 })
      mockedApi.trapperResearchProjects.mockResolvedValue({ results: [{ pk: 2, name: 'Doñana', acronym: 'DONA' }, { pk: 3, name: 'Tatra', acronym: 'TATR' }] })
      mockedApi.saveResearchProject.mockImplementation(async (p) => p)
      await openOrigin()
      await userEvent.click(screen.getByRole('button', { name: /Add a new research project/ }))
      await userEvent.click(screen.getByRole('button', { name: /From TRAPPER/ }))
      await userEvent.click(await screen.findByRole('checkbox', { name: 'DONA — Doñana' }))
      await userEvent.click(screen.getByRole('checkbox', { name: 'TATR — Tatra' }))
      await userEvent.click(screen.getByRole('button', { name: 'Add 2 research projects' }))

      await waitFor(() => expect(mockedApi.saveResearchProject).toHaveBeenCalledTimes(2))
      expect(await screen.findByLabelText('Research project')).toHaveValue('DONA — Doñana')
    })
  })

  it('needs a research project before the folder: the origin is the first step', async () => {
    render(<ImportSessionPage />)
    await screen.findByLabelText('Research project')

    expect(screen.getByRole('button', { name: /Continue to the images/ })).toBeDisabled()
    expect(screen.queryByLabelText('Folder path')).not.toBeInTheDocument()
  })

  it('shows what the scan warns about — a missing timestamp log, folders without a row — as warnings', async () => {
    mockedApi.scanSession.mockResolvedValue({
      ...SCAN, warnings: ["There are 2 FileTimestampLog files (a_FileTimestampLog.csv, b_FileTimestampLog.csv) and none is named after the folder — none was used."],
    })
    await scanSession()

    expect(await screen.findByText(/There are 2 FileTimestampLog files/)).toBeInTheDocument()
  })

  it('says that the timestamp log was found and its dates are imported', async () => {
    mockedApi.scanSession.mockResolvedValue({
      ...SCAN, warnings: [],
      deployments: SCAN.deployments.map((d) => ({ ...d, start_date: '2024-09-01T08:00:00', end_date: '2024-11-01T09:00:00', from_timestamp_log: true })),
      timestamp_log: { name: 'S_FileTimestampLog.csv', path: '/s/S_FileTimestampLog.csv', rows: SCAN.deployments.length, matched: SCAN.deployments.length, revision: null },
    })
    await scanSession()

    expect(await screen.findByText(/Timestamp log found:/)).toHaveTextContent('Timestamp log found: S_FileTimestampLog.csv. Its dates are imported.')
  })

  it('says, for each folder, whether it is in the timestamp log', async () => {
    mockedApi.scanSession.mockResolvedValue({
      ...SCAN, warnings: [],
      deployments: [{ ...SCAN.deployments[0], start_date: '2024-09-01T08:00:00', end_date: '2024-11-01T09:00:00', from_timestamp_log: true }, SCAN.deployments[1], SCAN.deployments[2]],
      timestamp_log: { name: 'S_FileTimestampLog.csv', path: '/s/S_FileTimestampLog.csv', rows: 1, matched: 1, revision: null },
    })
    await scanSession()

    expect(await screen.findByText(/Timestamp log found:/)).not.toHaveTextContent(/of 3/)
    expect(screen.getByRole('columnheader', { name: 'In the timestamp log' })).toBeInTheDocument()
    expect(screen.getAllByText('In the log')).toHaveLength(1)
    expect(screen.getAllByText('Not in the log')).toHaveLength(2)
  })

  it('warns, after the table of folders, of the entries of the timestamp log that have no folder', async () => {
    mockedApi.scanSession.mockResolvedValue({
      ...SCAN, warnings: [],
      timestamp_log: { name: 'S_FileTimestampLog.csv', path: '/s/S_FileTimestampLog.csv', rows: 3, matched: 1, revision: null, unmatched: ['R0003-OTHER_01', 'R0003-OTHER_02'] },
    })
    await scanSession()

    const warning = await screen.findByText(/entries of the timestamp log have no folder/)
    expect(warning).toHaveTextContent('2 entries of the timestamp log have no folder: R0003-OTHER_01, R0003-OTHER_02.')
    expect(screen.getByRole('table').compareDocumentPosition(warning) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()  // it comes after the table
  })

  it('says nothing about entries without a folder when there are none', async () => {
    mockedApi.scanSession.mockResolvedValue({
      ...SCAN, warnings: [],
      timestamp_log: { name: 'S_FileTimestampLog.csv', path: '/s/S_FileTimestampLog.csv', rows: 1, matched: 1, revision: null, unmatched: [] },
    })
    await scanSession()

    await screen.findByText(/Timestamp log found:/)
    expect(screen.queryByText(/of the timestamp log have no folder|entry of the timestamp log has/)).not.toBeInTheDocument()
  })

  it('has no timestamp log column when none was found', async () => {
    await scanSession()

    expect(screen.queryByText(/Timestamp log found:/)).not.toBeInTheDocument()
    expect(screen.queryByRole('columnheader', { name: 'In the timestamp log' })).not.toBeInTheDocument()
  })

  it('has a Back on the first step that goes back to the menu', async () => {
    const onBack = vi.fn()
    render(<ImportSessionPage onBack={onBack} />)

    await userEvent.click(screen.getByRole('button', { name: /Back/ }))

    expect(onBack).toHaveBeenCalledTimes(1)
  })

  it('has the camera, site and notes in a step of their own, locked until the dates are gone over', async () => {
    await toDetails()
    expect(screen.queryByRole('button', { name: /the details of DONA_01/ })).not.toBeInTheDocument() // locked
    expect(screen.getByRole('button', { name: 'Continue to more details' })).toBeEnabled()

    await toMoreDetailsSubstep()

    expect(await screen.findByRole('button', { name: /Open the details of DONA_01/ })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Edit When was it collected?' })).toBeInTheDocument()
  })

  it('lists the camera, site and notes of the deployments in a card of its own, to filter by name or by what is missing', async () => {
    await toMoreDetails()

    expect(await screen.findByText('Camera, site and notes')).toBeInTheDocument()
    expect(screen.getByText(/\d+ of \d+ deployment\(s\) with details/)).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('Filter the deployments'), 'DONA_02')
    expect(screen.queryByRole('button', { name: /the details of DONA_01/ })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: /the details of DONA_02/ })).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('Filter the deployments'), 'x')
    expect(screen.getByText('No deployment matches.')).toBeInTheDocument()
  })

  it('says nothing about a log when the session has none', async () => {
    await toDetails()
    await screen.findByText(/deployment\(s\) complete/)
    expect(screen.queryByText(/FileTimestampLog/)).not.toBeInTheDocument()
  })

  it('warns at the revision itself of how many of the deployments already exist', async () => {
    mockedApi.existingDeployments.mockResolvedValue({ results: { 'R0003-DONA_01': `${COLLECTION}/R0003-DONA_01`, 'R0003-DONA_02': `${COLLECTION}/R0003-DONA_02` } })
    await toDetails()

    expect(await screen.findByText(/Revision 3 already has 2 of these 2 deployment\(s\) in the collections folder/)).toBeInTheDocument()
    expect(screen.getByText('R0003-DONA_01, R0003-DONA_02', { selector: 'span' })).toBeInTheDocument()
  })

  describe('Epicollect5', () => {
    const ENTRY = { uuid: 'u1', title: 'DONA_01', created_at: '2026-10-01T10:00:00.000Z', fields: { habitat: 'Pine forest', setup_by: 'Ana' } }
    const on = () => mockedApi.getSettings.mockResolvedValue({ ...APP_SETTINGS, EPICOLLECT5: { ...APP_SETTINGS.EPICOLLECT5, enabled: true } })

    it('offers to import the deployments it has an entry for, and fills them in when asked', async () => {
      on()
      mockedApi.epicollectEntriesBatch.mockResolvedValue({ results: { DONA_01: ENTRY, DONA_02: null } })
      await toDetails()

      expect(await screen.findByText(/Epicollect5 has an entry for revision 3 of 1 of these 2 deployments/)).toBeInTheDocument()
      expect(mockedApi.epicollectEntriesBatch).toHaveBeenCalledWith(['DONA_01', 'DONA_02'], 3)
      await userEvent.click(screen.getByRole('button', { name: 'Import from Epicollect5' }))
      expect(await screen.findByText(/Filled in 1 of 2 from Epicollect5/)).toBeInTheDocument()
      await toMoreDetailsSubstep()
      await openMore('DONA_01', /^Site/)
      expect(screen.getByLabelText('Habitat')).toHaveValue('Pine forest')
    })

    it('warns, with a button to its settings, when it has no entry — or can not be read', async () => {
      on()
      const onOpenSettings = vi.fn()
      pageProps = { onOpenSettings }
      mockedApi.epicollectEntriesBatch.mockResolvedValue({ results: { DONA_01: null, DONA_02: null } })
      await toDetails()

      expect(await screen.findByText(/Epicollect5 has no entry for revision 3 of these deployments/)).toBeInTheDocument()
      await userEvent.click(screen.getByRole('button', { name: 'Open Epicollect5 settings' }))
      expect(onOpenSettings).toHaveBeenCalledWith('epicollect')
    })

    it('keeps the dates of the visits locked until Edit dates, and gives them back with Restore', async () => {
      await toDetails()
      expect(screen.queryByLabelText('Start')).not.toBeInTheDocument()
      expect(screen.getByText(/Locked · Field work \(R0003 → R0004\)/)).toBeInTheDocument()
      await userEvent.click(screen.getByRole('button', { name: 'Edit dates' }))

      expect(screen.getByLabelText('Start')).toBeInTheDocument()
      expect(screen.getByText(/Unlocked · Custom override/)).toBeInTheDocument()
      expect(screen.queryByText(/Quick fill from detected sources/)).not.toBeInTheDocument()   // the dates are the visits' or what is typed
      fireEvent.change(screen.getByLabelText('Start'), { target: { value: '2026-10-05T10:00' } })
      expect(screen.getByLabelText('Start')).toHaveValue('2026-10-05T10:00')
      await userEvent.click(screen.getByRole('button', { name: 'Restore from Visits of the field work' }))
      expect(screen.getByLabelText('Start')).toHaveValue('2026-10-02T08:00')
      await userEvent.click(screen.getByRole('button', { name: 'Apply changes' }))
      expect(screen.queryByLabelText('Start')).not.toBeInTheDocument()
    })

  })

  it('says in the postvalidation that some checks are customized in the settings, and has no fields for them', async () => {
    await toDetails()
    await next()

    expect(await screen.findByText(/Some of these checks can be customized in the settings \(Settings › Postvalidation\)/)).toBeInTheDocument()
    expect(screen.queryByLabelText('Tolerance (hours)')).not.toBeInTheDocument()
    expect(screen.queryByLabelText('Sequence gap (seconds)')).not.toBeInTheDocument()
  })

  it('has a section to choose the checks and another for how they went', async () => {
    await toDetails()
    await next()

    expect(await screen.findByText('Choose the checks', { selector: 'h4' })).toBeInTheDocument()
    expect(screen.getByText('Check results', { selector: 'h4' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Run again' })).not.toBeInTheDocument() // nothing has run yet

    await userEvent.click(screen.getByRole('button', { name: 'Run checks' }))
    expect(await screen.findByRole('button', { name: 'Run again' })).toBeInTheDocument()
    expect(screen.getByText('1. Choose the checks', { selector: 'h4' })).toBeInTheDocument() // done, shut, with its pencil
  })

  it('gives a folder the dates of its visit again when its visit is changed (#402)', async () => {
    await toDetails()
    await userEvent.click(screen.getByRole('button', { name: 'Back' }))
    await userEvent.click(screen.getByRole('button', { name: 'Clear the visit of DONA_01' }))
    await userEvent.click(screen.getByRole('combobox', { name: 'Visit of DONA_01' }))
    await userEvent.click(screen.getAllByRole('option')[0])
    await next()
    await screen.findAllByText(/R0003-DONA_01/)
    await next()
    await userEvent.click(await screen.findByRole('button', { name: 'Run checks' }))

    await waitFor(() => expect(mockedApi.validateDeployment).toHaveBeenCalledTimes(2))
    expect(mockedApi.validateDeployment.mock.calls[0][1].start_date).toBe('2026-10-02T08:00:00+02:00')   // the visit's, not the images'
    expect(mockedApi.validateDeployment.mock.calls[0][1].end_date).toBe('2026-11-02T08:14:05+01:00')
  })

  it('gives the folders the dates of their visits again when the visits ticked change (#402)', async () => {
    await toDetails()
    await userEvent.click(screen.getByRole('button', { name: 'Back' }))
    await userEvent.click(screen.getByRole('button', { name: 'Back' }))
    await userEvent.click(screen.getByRole('checkbox', { name: 'Select none' }))
    await userEvent.click(screen.getByRole('checkbox', { name: /^Select all/ }))
    await userEvent.click(screen.getByRole('button', { name: /Continue to the images/ }))
    await next()
    await screen.findAllByText(/R0003-DONA_01/)
    await next()
    await userEvent.click(await screen.findByRole('button', { name: 'Run checks' }))

    await waitFor(() => expect(mockedApi.validateDeployment).toHaveBeenCalledTimes(2))
    expect(mockedApi.validateDeployment.mock.calls.map((c) => c[1].start_date)).toEqual(['2026-10-02T08:00:00+02:00', '2026-10-02T09:30:00+02:00'])
  })

  it('says in plain words which date of which deployment the checks refused (#402)', async () => {
    mockedApi.validateDeployment.mockRejectedValueOnce(Object.assign(new Error('deployment.start_date: Value error'), {
      problem: { errors: [{ loc: ['body', 'deployment', 'start_date'] }] },
    }))
    await toDetails()
    await next()
    await userEvent.click(await screen.findByRole('button', { name: 'Run checks' }))

    expect((await screen.findAllByText(/The start date of R0003-DONA_01 is not written as the checks ask for it \(2026-01-09T11:24:00\+01:00\): 2026-10-02T08:00:00\+02:00\./)).length).toBeGreaterThan(0)
  })

  it('checks each deployment after the details', async () => {
    await toDetails()
    await next()
    await userEvent.click(await screen.findByRole('button', { name: 'Run checks' }))

    await waitFor(() => expect(mockedApi.validateDeployment).toHaveBeenCalledTimes(2))
    expect(mockedApi.validateDeployment.mock.calls.map((c) => c[1].deployment_id)).toEqual(['R0003-DONA_01', 'R0003-DONA_02'])
    expect(mockedApi.validateDeployment.mock.calls[0][1].start_date).toBe('2026-10-02T08:00:00+02:00')   // the visit's, in the timezone of the location
  })

  it('imports every deployment into the revision’s collection and offers to open it', async () => {
    await toDetails()
    await next() // details → checks
    await nextFromChecks() // checks → prepare
    await prepareAndSave()

    await screen.findByText(/Deployments saved to collection/)
    // prepared into the revision's collection, then saved — consolidated and sealed — there
    expect(mockedApi.preprocess.mock.calls.map((c) => [c[0], c[1], c[3].deployment_id])).toEqual([
      ['/s/DONA_01', COLLECTION, 'R0003-DONA_01'], ['/s/DONA_02', COLLECTION, 'R0003-DONA_02'],
    ])
    expect(mockedApi.preprocess.mock.calls[0][2]).toBe('R0003')
    expect(mockedApi.preprocess.mock.calls[0][4]).toEqual(expect.objectContaining({ rename: true, research_project: 'Doñana' }))
    expect(mockedApi.consolidate.mock.calls.map((c) => [c[0], c[1], c[2].deployment_id])).toEqual([
      ['/s/DONA_01', COLLECTION, 'R0003-DONA_01'], ['/s/DONA_02', COLLECTION, 'R0003-DONA_02'],
    ])
    await userEvent.click(screen.getByRole('button', { name: /What was saved/ }))
    await userEvent.click(screen.getByRole('button', { name: 'Open folder' }))
    expect(mockedApi.openFolder).toHaveBeenCalledWith(COLLECTION)
  })

  it('has Processing steps, Processing results and Review and save — as Import deployment has: nothing is sealed until it is saved', async () => {
    await toDetails()
    await next(); await nextFromChecks()

    expect(await screen.findByText('Processing steps', { selector: 'h4' })).toBeInTheDocument()
    expect(screen.getByText('Processing results', { selector: 'h4' })).toBeInTheDocument()
    expect(screen.getByText('Review and save', { selector: 'h4' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Prepare 2 deployments' }))
    expect(await screen.findByText('2 of 2 deployments prepared')).toBeInTheDocument()
    expect(mockedApi.consolidate).not.toHaveBeenCalled()   // prepared, not saved

    await userEvent.click(screen.getByRole('button', { name: 'Continue to review and save' }))
    const review = screen.getByRole('region', { name: 'What is going to be saved' })
    expect(within(review).getByText('R0003-DONA_01')).toBeInTheDocument()
    expect(screen.getByText('Saving seals the deployments')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Save 2 deployments to my collection' }))

    await screen.findByText(/Deployments saved to collection/)
    expect(mockedApi.consolidate).toHaveBeenCalledTimes(2)
  })

  it('lets the optional preparation steps be switched off before importing', async () => {
    await toDetails()
    await next(); await nextFromChecks()
    await userEvent.click(await screen.findByRole('checkbox', { name: 'Resize the images' }))
    await prepareAndSave()

    await screen.findByText(/Deployments saved to collection/)
    expect(mockedApi.preprocess.mock.calls[0][4]).toEqual(expect.objectContaining({ rename: true, resize: false }))
  })

  it('goes from a deployment whose dates fail to Check and fix dates, and back to the same step (#308)', async () => {
    mockedApi.validateDeployment.mockImplementation(async (folder: string) => ({
      checked_count: 10, deployment_id: { ok: true, message: 'fine' }, sd_card: { ok: true, message: 'fine' },
      out_of_range: folder === '/s/DONA_01' ? [{ path: 'IMG_0001.jpg', date: '2020-01-01T00:00:00', rule: 'first', expected: 'x' }] : [],
    }))
    mockedApi.timefixTimeline.mockResolvedValue({ folder: '/s/DONA_01', period: null, tolerance_hours: 1, images: [], segments: [], undated: [], outside: 0, problems: [], ok: true, corrections: [] })
    await toDetails()
    await next() // details → checks
    await userEvent.click(screen.getByRole('button', { name: 'Run checks' }))
    expect(screen.queryByRole('button', { name: 'Fix the dates and times of R0003-DONA_02' })).not.toBeInTheDocument()
    await userEvent.click(await screen.findByRole('button', { name: 'Fix the dates and times of R0003-DONA_01' }))

    expect(await screen.findByRole('heading', { name: 'Check and fix dates and times' })).toBeInTheDocument()
    await waitFor(() => expect(mockedApi.timefixTimeline).toHaveBeenCalledWith(expect.objectContaining({ folder: '/s/DONA_01' })))
    mockedApi.validateDeployment.mockResolvedValue({ checked_count: 7, out_of_range: [], deployment_id: { ok: true, message: 'fine' }, sd_card: { ok: true, message: 'fine' } })
    await userEvent.click(screen.getAllByRole('button', { name: 'Back' })[0])
    await waitFor(() => expect(screen.getByTestId('path')).toHaveTextContent(/^Menu › Import the images$/))   // the header says where one is again

    await waitFor(() => expect(screen.queryByRole('heading', { name: 'Check and fix dates and times' })).not.toBeInTheDocument())
    // checked again on coming back: nothing left to fix, and the images are counted as they are now
    await waitFor(() => expect(screen.getByRole('button', { name: 'Continue' })).toBeEnabled())
    expect(screen.queryByRole('button', { name: /^Fix the dates and times of/ })).not.toBeInTheDocument()
    expect(within(screen.getByLabelText('Summary')).getByText('14')).toBeInTheDocument()
    expect(screen.getByText('14 images')).toBeInTheDocument()   // the chip above the step counts them again too
  })

  it('prepares again a deployment whose dates were fixed after it was prepared (#308)', async () => {
    mockedApi.validateDeployment.mockImplementation(async (folder: string) => ({
      checked_count: 10, deployment_id: { ok: true, message: 'fine' }, sd_card: { ok: true, message: 'fine' },
      out_of_range: folder === '/s/DONA_01' ? [{ path: 'IMG_0001.jpg', date: '2020-01-01T00:00:00', rule: 'first', expected: 'x' }] : [],
    }))
    mockedApi.timefixTimeline.mockResolvedValue({ folder: '/s/DONA_01', period: null, tolerance_hours: 1, images: [], segments: [], undated: [], outside: 0, problems: [], ok: true, corrections: [] })
    await toChecksSubstep()
    await userEvent.click(screen.getByRole('button', { name: 'Run checks' }))   // the checks of the images, run again after fixing
    await waitFor(() => expect(mockedApi.validateImages).toHaveBeenCalledTimes(2))
    await userEvent.click(await screen.findByRole('button', { name: /^Continue (with|to the dates)/ })) // images → dates
    await assignLocations()
    await toDetailsSubstep()
    await screen.findAllByText(/R0003-DONA_01/)
    await next() // details → checks
    await userEvent.click(screen.getByRole('button', { name: 'Run checks' }))
    await userEvent.type(await screen.findByLabelText('Why it is right: Image dates fit the deployment of R0003-DONA_01'), 'Looked at')
    await userEvent.click(screen.getByRole('button', { name: /^Accept with reason:/ }))
    await next() // checks → prepare
    await userEvent.click(await screen.findByRole('button', { name: 'Prepare 2 deployments' }))
    expect(await screen.findByText('2 of 2 deployments prepared')).toBeInTheDocument()

    await userEvent.click(screen.getAllByRole('button', { name: 'Back' })[0]) // prepare → checks
    await userEvent.click(await screen.findByRole('button', { name: 'Fix the dates and times of R0003-DONA_01' }))
    await screen.findByRole('heading', { name: 'Check and fix dates and times' })
    mockedApi.validateDeployment.mockResolvedValue({ checked_count: 7, out_of_range: [], deployment_id: { ok: true, message: 'fine' }, sd_card: { ok: true, message: 'fine' } })
    const imagesChecked = mockedApi.validateImages.mock.calls.length
    await userEvent.click(screen.getAllByRole('button', { name: 'Back' })[0]) // fixing → checks
    await waitFor(() => expect(screen.getByRole('button', { name: 'Continue' })).toBeEnabled())
    await next() // checks → prepare

    expect(await screen.findByRole('button', { name: 'Prepare 2 deployments' })).toBeInTheDocument()   // the folder fixed may have been another one
    expect(mockedApi.validateImages.mock.calls.length).toBe(imagesChecked + 2)
    expect(screen.queryByRole('button', { name: /^Save \d+ deployments? to my collection$/ })).not.toBeInTheDocument()
  })

  it('checks, after fixing dates, a folder whose images could not be checked before (#308)', async () => {
    let down = true
    mockedApi.validateImages.mockImplementation(async (path) => {
      if (down && path === '/s/DONA_02') throw new Error('Could not read them.')
      return { checked_count: 10, corrupted: [] }
    })
    mockedApi.validateDeployment.mockImplementation(async (folder: string) => ({
      checked_count: 10, deployment_id: { ok: true, message: 'fine' }, sd_card: { ok: true, message: 'fine' },
      out_of_range: folder === '/s/DONA_01' ? [{ path: 'IMG_0001.jpg', date: '2020-01-01T00:00:00', rule: 'first', expected: 'x' }] : [],
    }))
    mockedApi.timefixTimeline.mockResolvedValue({ folder: '/s/DONA_01', period: null, tolerance_hours: 1, images: [], segments: [], undated: [], outside: 0, problems: [], ok: true, corrections: [] })
    await toChecksSubstep()
    await userEvent.click(screen.getByRole('button', { name: 'Run checks' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Continue with 1 folder' }))
    await assignLocations()
    await toDetailsSubstep()
    await screen.findAllByText(/R0003-DONA_01/)
    await next() // details → checks
    await userEvent.click(screen.getByRole('button', { name: 'Run checks' }))
    await userEvent.click(await screen.findByRole('button', { name: 'Fix the dates and times of R0003-DONA_01' }))
    await screen.findByRole('heading', { name: 'Check and fix dates and times' })
    down = false
    mockedApi.validateDeployment.mockClear()
    await userEvent.click(screen.getAllByRole('button', { name: 'Back' })[0])

    await waitFor(() => expect(mockedApi.validateDeployment.mock.calls.map((c) => c[0])).toEqual(['/s/DONA_01', '/s/DONA_02']))
  })

  it('accepts a failed Must pass check for one deployment only, and keeps the reason in its comments (#303)', async () => {
    mockedApi.validateDeployment.mockImplementation(async (folder: string) => ({
      checked_count: 10, deployment_id: { ok: true, message: 'fine' }, sd_card: { ok: true, message: 'fine' },
      out_of_range: folder === '/s/DONA_01' ? [{ path: 'IMG_0001.jpg', date: '2020-01-01T00:00:00', rule: 'first', expected: 'x' }] : [],
    }))
    await toDetails()
    await next() // details → checks
    await userEvent.click(screen.getByRole('button', { name: 'Run checks' }))
    const reason = await screen.findByLabelText('Why it is right: Image dates fit the deployment of R0003-DONA_01')
    expect(screen.queryByLabelText(/of R0003-DONA_02$/)).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Continue' })).toBeDisabled()
    await userEvent.type(reason, 'No photo of the trapper')
    await userEvent.click(screen.getByRole('button', { name: /^Accept with reason:/ }))
    expect(screen.getByText(/passed or were accepted, so you can continue/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Run again' }))   // another run, another acceptance
    const again = await screen.findByLabelText('Why it is right: Image dates fit the deployment of R0003-DONA_01')
    expect(screen.getByRole('button', { name: 'Continue' })).toBeDisabled()
    await userEvent.type(again, 'No photo of the trapper')
    await userEvent.click(screen.getByRole('button', { name: /^Accept with reason:/ }))

    await next() // checks → prepare
    await prepareAndSave()
    await screen.findByText(/Deployments saved to collection/)
    const note = `Accepted although "Image dates fit the deployment" failed (1 image(s) outside the deployment's dates): No photo of the trapper`
    for (const calls of [mockedApi.preprocess.mock.calls.map((c) => c[3]), mockedApi.consolidate.mock.calls.map((c) => c[2])]) {
      expect(calls.map((d) => d.comments)).toEqual([note, null])
    }
  })

  it('offers to go on to the upload of the revision’s collection once the session is imported', async () => {
    const onUpload = vi.fn()
    pageProps = { onUpload }
    await toDetails()
    await next() // details → checks
    await nextFromChecks() // checks → prepare
    expect(screen.queryByRole('button', { name: 'Upload to TRAPPER' })).not.toBeInTheDocument()
    await prepareAndSave()

    await screen.findByText(/Deployments saved to collection/)
    await userEvent.click(screen.getByRole('button', { name: 'Upload to TRAPPER' }))
    expect(onUpload).toHaveBeenCalledWith({ researchProjectId: 'DONA', collection: 'R0003' })
  })

  it('goes on past a deployment that fails to be prepared and prepares again only what is left', async () => {
    let failing = true
    mockedApi.preprocess.mockImplementation(async (_s, _d, _n, deployment, _p, onEvent) => {
      if (failing && deployment.deployment_id.endsWith('01')) throw new Error('disk full')
      onEvent({ type: 'done', dest_dir: `${COLLECTION}/${deployment.deployment_id}`, processed: 1, skipped: 0 })
    })
    await toDetails()
    await next(); await nextFromChecks()
    await userEvent.click(await screen.findByRole('button', { name: 'Prepare 2 deployments' }))

    await screen.findByText(/disk full/)
    expect(mockedApi.preprocess).toHaveBeenCalledTimes(2)
    failing = false
    await userEvent.click(screen.getByRole('button', { name: 'Prepare the 1 left' }))

    await screen.findByText('2 of 2 deployments prepared')
    expect(mockedApi.preprocess).toHaveBeenCalledTimes(3)
    expect(mockedApi.preprocess.mock.calls[2][3].deployment_id).toBe('R0003-DONA_01')
    await userEvent.click(screen.getByRole('button', { name: 'Continue to review and save' }))
    await userEvent.click(screen.getByRole('button', { name: 'Save 2 deployments to my collection' }))
    await screen.findByText(/Deployments saved to collection/)
  })

  it('asks the same fields as a single deployment — and sends them with the deployment', async () => {
    await toMoreDetails()
    await openMore('DONA_01', /^Site/)
    await userEvent.click(screen.getByRole('button', { name: 'Edit details' }))   // the details are the visit's, locked, until they are unlocked
    fireEvent.change(screen.getByLabelText('Set up by'), { target: { value: 'Ana' } })
    await openMore('DONA_01', /^Grouping and notes/)
    fireEvent.change(screen.getByLabelText('Comments'), { target: { value: 'Near the pond' } })
    await openMore('DONA_01', /^Camera/)
    fireEvent.change(screen.getByLabelText('Height above the ground (m)'), { target: { value: '1.2' } })
    await next(); await nextFromChecks()
    await prepareAndSave()

    await screen.findByText(/Deployments saved to collection/)
    expect(mockedApi.preprocess.mock.calls[0][3]).toEqual(expect.objectContaining({ setup_by: 'Ana', comments: 'Near the pond', camera_height: 1.2 }))
    expect(mockedApi.preprocess.mock.calls[1][3].setup_by).toBe('Ana') // each deployment has its own: the one the visit says
    expect(mockedApi.consolidate.mock.calls[0][2]).toEqual(expect.objectContaining({ setup_by: 'Ana', comments: 'Near the pond', camera_height: 1.2 }))
  })

  it('does not offer to fill in from a previous revision once it is known there is none', async () => {
    mockedApi.previousDeployments.mockResolvedValue({ results: { 'R0003-DONA_01': null, 'R0003-DONA_02': null } })
    await toDetails()
    await waitFor(() => expect(mockedApi.previousDeployments).toHaveBeenCalled())

    await waitFor(() => expect(screen.queryByRole('button', { name: /Copy from revision/ })).not.toBeInTheDocument())
    expect(screen.queryByRole('button', { name: 'Fill from the previous revision' })).not.toBeInTheDocument()
  })

})


describe('an import session of visits', () => {
  const visit = (n: number) => screen.getAllByRole('checkbox', { name: /^the visit / })[n]

  beforeEach(() => {
    mockedApi.closedVisits.mockResolvedValue({ results: CLOSED })
    mockedApi.getSettings.mockResolvedValue({ ...APP_SETTINGS, FIELDWORK: { ...APP_SETTINGS.FIELDWORK, sd_cards: [
      { label: 'A13', brand: 'SanDisk', capacity: '64 GB', in_service: null, research_project: 'DONA' }, { label: 'B2', brand: null, capacity: null, in_service: null, research_project: 'DONA' },
      { label: 'Z9', brand: null, capacity: null, in_service: null, research_project: 'OTHER' },
    ] } })
  })

  /** The origin: the project and the two visits of the session R0002 ticked, then the folder of the session. */
  async function toTheFolders() {
    render(<ImportSessionPage {...pageProps} />)
    await pickProject()
    expect(await screen.findByRole('checkbox', { name: /the visit R0002 to DONA_01/ })).toBeChecked()   // the visits of the latest revision are ticked from the start
    expect(screen.getByRole('checkbox', { name: /the visit R0002 to DONA_02/ })).toBeChecked()
    await userEvent.click(screen.getByRole('button', { name: /Continue to the images/ }))
    await userEvent.click(await screen.findByRole('button', { name: 'Browse…' }))
    await screen.findByDisplayValue('/s')
    await userEvent.click(screen.getByRole('button', { name: 'Scan' }))
    await screen.findByRole('checkbox', { name: 'DONA_01' })
  }

  it('offers the visits of the project to tick, and needs one to go on', async () => {
    render(<ImportSessionPage {...pageProps} />)
    await pickProject()

    // the latest revision is picked, with all its visits ticked
    await screen.findAllByRole('checkbox', { name: /^the visit / })
    await waitFor(() => expect(screen.getAllByRole('checkbox', { name: /^the visit / })).toHaveLength(2))
    expect(visit(0)).toBeChecked()
    expect(visit(1)).toBeChecked()
    expect(screen.getByRole('button', { name: /Continue to the images/ })).toBeEnabled()
    await userEvent.click(visit(0))
    await userEvent.click(visit(1))
    expect(screen.getByRole('button', { name: /Continue to the images/ })).toBeDisabled()                   // needs one
  })

  it('has a square for each revision with visits to import, and shows only the visits of the one picked', async () => {
    render(<ImportSessionPage {...pageProps} />)
    await pickProject()
    await screen.findAllByRole('checkbox', { name: /^the visit / })
    const squares = screen.getByRole('group', { name: 'Revision' })

    expect(within(squares).getAllByRole('button').map((b) => b.textContent)).toEqual(['All revisions3 visits to import', 'R00022 visits to import', 'R00011 visit to import'])
    expect(within(squares).getByRole('button', { name: /^R0002/ })).toHaveAttribute('aria-pressed', 'true')   // the latest is picked from the start
    expect(screen.getAllByRole('checkbox', { name: /^the visit / })).toHaveLength(2) // only the visits of R0002, all ticked
    expect(visit(0)).toBeChecked()
    await userEvent.click(within(squares).getByRole('button', { name: /^R0001/ })) // another revision: its visits are ticked, not the ones of the other
    expect(screen.getAllByRole('checkbox', { name: /^the visit / })).toHaveLength(1)
    expect(screen.getByRole('checkbox', { name: /^the visit / })).toBeChecked()
    await userEvent.click(within(squares).getByRole('button', { name: /^All revisions/ }))
    expect(screen.getAllByRole('checkbox', { name: /^the visit / })).toHaveLength(3)    // all of them offered, none ticked
    expect(visit(0)).not.toBeChecked()
  })

  it('with one visit works as Import deployment: the folder is the deployment\'s, with the images in it', async () => {
    mockedApi.scanFolder.mockResolvedValue({ file_count: 24, image_count: 24, warnings: [] })
    render(<ImportSessionPage {...pageProps} />)
    await pickProject()
    await userEvent.click(await screen.findByRole('checkbox', { name: /the visit R0002 to DONA_02/ }))   // the two visits of the revision are ticked: one is taken off
    await userEvent.click(screen.getByRole('button', { name: /Continue to the images/ }))

    expect(await screen.findByText('Folder with the images')).toBeInTheDocument()
    await userEvent.click(await screen.findByRole('button', { name: 'Browse…' }))
    await screen.findByDisplayValue('/s')
    await userEvent.click(screen.getByRole('button', { name: 'Scan' }))

    // the images of the folder are counted, as Import deployment does — not a folder with subfolders
    expect(await screen.findByText(/24 images/)).toBeInTheDocument()
    expect(mockedApi.scanFolder).toHaveBeenCalledWith('/s')
    expect(mockedApi.scanSession).not.toHaveBeenCalled()
    expect(screen.queryByText(/subfolder\(s\)/)).not.toBeInTheDocument()
    await choose('SD card of s', 'B2')
    expect(screen.getByRole('button', { name: 'Continue to the checks' })).toBeEnabled() // the folder is linked to the one visit
  })

  it('hands a single visit over, when the page is Import deployments: it is one deployment, and Import deployment takes it', async () => {
    const onSingleVisit = vi.fn()
    render(<ImportSessionPage {...pageProps} title="Import deployments" onSingleVisit={onSingleVisit} />)
    await pickProject()
    expect(screen.getByRole('heading', { name: 'Import deployments' })).toBeInTheDocument()
    await userEvent.click(await screen.findByRole('checkbox', { name: /the visit R0002 to DONA_02/ }))   // the two visits of the revision are ticked: one is taken off
    await userEvent.click(screen.getByRole('button', { name: /Continue to the images/ }))

    expect(onSingleVisit).toHaveBeenCalledWith(expect.objectContaining({ researchProjectId: 'DONA', visit: expect.objectContaining({ location_id: 'DONA_01', session: 'R0002' }) }))
    expect(screen.queryByText('Folder with the images')).not.toBeInTheDocument()
  })

  it('opens with the visits ticked in the visit dashboard, with the revision they are of, instead of the latest revision with all its visits', async () => {
    mockedApi.closedVisits.mockResolvedValue({ results: [...REVISION_3, ...CLOSED] })
    render(<ImportSessionPage {...pageProps} initialVisits={[{ researchProjectId: 'DONA', visit: CLOSED[2].visit }]} />)   // the one of R0001
    await pickProject()

    expect(await screen.findByRole('checkbox', { name: 'the visit R0001 to DONA_01' })).toBeChecked()
    expect(screen.queryByRole('checkbox', { name: 'the visit R0003 to DONA_01' })).not.toBeInTheDocument()   // only the visits of its revision are offered
    expect(screen.getByRole('button', { name: /Continue to the images/ })).toBeEnabled()
  })

  it('says there is nothing to import, and offers to register the visits, when the project has no visit whose card was collected', async () => {
    mockedApi.closedVisits.mockResolvedValue({ results: [] })
    const onRegisterVisits = vi.fn()
    render(<ImportSessionPage {...pageProps} onRegisterVisits={onRegisterVisits} />)
    await pickProject()

    expect(await screen.findByText(/There is no visit of DONA whose card was collected and has no deployment/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Continue to the images/ })).toBeDisabled()          // there is nothing to import: a deployment is always of a visit
    await userEvent.click(screen.getByRole('button', { name: 'Register the visits' }))
    expect(onRegisterVisits).toHaveBeenCalledWith('DONA')
  })

  it('shows the visits in the table of the dashboards, filtered by collected, with a box in each row', async () => {
    render(<ImportSessionPage {...pageProps} />)
    await pickProject()

    expect(await screen.findByRole('table', { name: 'Collected visits' })).toBeInTheDocument()
    expect(await screen.findByText(/Status: Collected/)).toBeInTheDocument()
  })

  it('asks how to import several visits, when it can: all at once, or one after another — which hands them over in order', async () => {
    const onQueue = vi.fn()
    render(<ImportSessionPage {...pageProps} title="Import deployments" onSingleVisit={vi.fn()} onQueue={onQueue} />)
    await pickProject()
    expect(await screen.findByRole('radiogroup', { name: 'How to import them' })).toBeInTheDocument()   // the two visits are ticked from the start
    await userEvent.click(screen.getByRole('checkbox', { name: /the visit R0002 to DONA_02/ }))
    expect(screen.queryByRole('radiogroup', { name: 'How to import them' })).not.toBeInTheDocument()   // with one it is Import deployment: nothing to ask
    await userEvent.click(screen.getByRole('checkbox', { name: /the visit R0002 to DONA_02/ }))

    const how = screen.getByRole('radiogroup', { name: 'How to import them' })
    expect(within(how).getByRole('radio', { name: /All at once/ })).toBeChecked()                       // as it was
    expect(screen.getByRole('button', { name: /Continue to the images/ })).toBeInTheDocument()
    await userEvent.click(within(how).getByRole('radio', { name: /One after another/ }))
    await userEvent.click(screen.getByRole('button', { name: /Start with the first/ }))

    expect(onQueue).toHaveBeenCalledTimes(1)
    expect(onQueue.mock.calls[0][0].map((t: { visit: { location_id: string } }) => t.visit.location_id)).toEqual(['DONA_01', 'DONA_02'])   // in order of the sites
    expect(screen.queryByText('Folder with the images')).not.toBeInTheDocument()
  })

  it('goes on to the folder of all of them when all at once is the way, as it always did', async () => {
    const onQueue = vi.fn()
    render(<ImportSessionPage {...pageProps} title="Import deployments" onSingleVisit={vi.fn()} onQueue={onQueue} />)
    await pickProject()
    expect(await screen.findByRole('checkbox', { name: /the visit R0002 to DONA_01/ })).toBeChecked()   // the visits of the latest revision are ticked from the start
    expect(screen.getByRole('checkbox', { name: /the visit R0002 to DONA_02/ })).toBeChecked()
    await userEvent.click(screen.getByRole('button', { name: /Continue to the images/ }))

    expect(onQueue).not.toHaveBeenCalled()
    expect(await screen.findByRole('button', { name: 'Browse…' })).toBeInTheDocument()
  })

  it('has the default research project fixed, as Import deployment does, when the page is Import deployments', async () => {
    mockedApi.getSettings.mockResolvedValue({ GENERAL: { default_research_project: 'DONA' } } as never)
    const onSingleVisit = vi.fn()
    render(<ImportSessionPage {...pageProps} title="Import deployments" onSingleVisit={onSingleVisit} />)

    // the research project is the default one: it is not asked, nor said — the step asks for the revision and the visits
    expect(await screen.findByText('When did you put the SD cards in the cameras?')).toBeInTheDocument()
    expect(screen.queryByText('Which research project?')).not.toBeInTheDocument()
    expect(screen.queryByText(/The import is of the default research project/)).not.toBeInTheDocument()
    expect(screen.queryByLabelText('Research project')).not.toBeInTheDocument()
    await userEvent.click(await screen.findByRole('checkbox', { name: /the visit R0002 to DONA_02/ })) // its visits are there already, ticked: one is taken off
    await userEvent.click(screen.getByRole('button', { name: /Continue to the images/ }))
    expect(onSingleVisit).toHaveBeenCalledWith(expect.objectContaining({ researchProjectId: 'DONA' }))
  })

  it('offers only the visits of one session once one is ticked: the session is the revision', async () => {
    render(<ImportSessionPage {...pageProps} />)
    await pickProject()
    await screen.findAllByRole('checkbox', { name: /^the visit / })

    await userEvent.click(within(screen.getByRole('group', { name: 'Revision' })).getByRole('button', { name: /^All revisions/ }))   // all the visits offered, none ticked
    await userEvent.click(visit(0)) // R0002
    expect(visit(2)).toBeDisabled() // R0001
    expect(visit(1)).toBeEnabled()
    await userEvent.click(visit(0))
    expect(visit(2)).toBeEnabled()
  })

  it('links each folder to the visit of the location its name says, and asks its SD card', async () => {
    await toTheFolders()

    expect(screen.getByRole('combobox', { name: 'Visit of DONA_01' })).toHaveTextContent('R0002-DONA_01')
    expect(screen.getByRole('combobox', { name: 'Visit of DONA_02' })).toHaveTextContent('R0002-DONA_02')
    expect(screen.getByText(/Every folder has its visit/)).toBeInTheDocument()
    expect(await optionsOf('SD card of DONA_01')).toEqual(['A13', 'B2'])
    expect(screen.getByRole('combobox', { name: 'SD card of DONA_01' })).toHaveTextContent('Optional · SD card…')   // none said until one is picked
    // the card is found by typing part of it — its brand too —, and each says its capacity and brand
    await userEvent.click(screen.getByRole('combobox', { name: 'SD card of DONA_01' }))
    await userEvent.type(screen.getByRole('textbox', { name: 'Filter SD card of DONA_01' }), 'san')
    expect(screen.getAllByRole('option').map((o) => o.textContent)).toEqual(['A1364 GB · SanDisk'])
    await userEvent.click(screen.getByRole('option'))
    expect(screen.getByRole('combobox', { name: 'SD card of DONA_01' })).toHaveTextContent('A13')
    // the dates of a folder are those of its visit: the card put in → collected
    expect(screen.getByLabelText('Dates of the folder DONA_02')).toHaveTextContent('5 Aug 2026, 09:30 → 2 Oct 2026, 10:00')
  })

  it('heads the list of folders with how many have a visit, and tells them apart and filters them by name', async () => {
    await toTheFolders()
    // the two folders that matched a visit by name have one; there is no more
    expect(screen.getByText(/2 of 2 folders have a visit/)).toBeInTheDocument()
    expect(screen.getByRole('progressbar', { name: 'Folders with a visit' })).toHaveAttribute('aria-valuenow', '100')

    await userEvent.click(screen.getByRole('tab', { name: 'Missing 0' }))
    expect(screen.queryByRole('checkbox', { name: 'DONA_01' })).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('tab', { name: 'All 2' }))
    await userEvent.type(screen.getByRole('textbox', { name: 'Filter the folders by name' }), 'DONA_02')
    expect(screen.queryByRole('checkbox', { name: 'DONA_01' })).not.toBeInTheDocument()
    expect(screen.getByRole('checkbox', { name: 'DONA_02' })).toBeInTheDocument()
  })

  it('cannot go on while a folder has no visit, and a visit is of one folder only', async () => {
    await toTheFolders()

    await userEvent.click(screen.getByRole('button', { name: 'Clear the visit of DONA_01' }))
    expect(screen.getByText(/A folder has no visit yet/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Continue to the checks/ })).toBeDisabled()
    // the visit left is offered to the folder without one, and not to the other that has its own
    expect(await optionsOf('Visit of DONA_01')).toEqual(['R0002-DONA_01'])
    // and, while it has none, suggested: the visit to the location its name says, applied with one click
    await userEvent.click(screen.getByRole('button', { name: 'Apply R0002-DONA_01 to Visit of DONA_01' }))
    expect(screen.getByRole('combobox', { name: 'Visit of DONA_01' })).toHaveTextContent('R0002-DONA_01')
    expect(screen.getByRole('button', { name: /Continue to the checks/ })).toBeEnabled()
  })

  it('takes the location, the revision, the dates and the camera from the visits', async () => {
    await toTheFolders()
    await next() // images → dates

    // the locations are the visits': nothing is asked of where they were taken, and the step starts at the dates
    expect(await screen.findByText(/The revision is the one of the visits you chose/)).toBeInTheDocument()
    expect(screen.queryByLabelText('What revision number are you importing?')).not.toBeInTheDocument() // the visits give it: it is not asked
    expect(screen.getAllByText('R0002-DONA_01').length).toBeGreaterThan(0) // the id the revision gives the deployment
    expect(screen.queryByText('Where were they taken?')).not.toBeInTheDocument()
    expect(screen.queryByLabelText('Location of DONA_01')).not.toBeInTheDocument()
    expect(await screen.findByText(/Locked · Field work \(R0002 → R0003\)/)).toBeInTheDocument()   // the dates are the visits', locked
    expect(screen.getAllByText('Visits R0002 → R0003').length).toBeGreaterThan(0) // what each row says its dates come from: the visit that left the card, and the one that collected it
    await toMoreDetailsSubstep()
    await openMore('DONA_01', /^Camera/)
    expect(screen.getByLabelText('Camera model')).toHaveValue('Reconyx HC600')
    // what the visit says is shown, not edited, until Edit details unlocks it — which keeps the values
    const card = screen.getByRole('region', { name: 'Pre-filled details' })
    expect(card).toHaveTextContent('Locked · Visit R0002')
    expect(within(card).queryByText(/Previous deployment:/)).not.toBeInTheDocument()
    expect(screen.getByLabelText('Camera model')).toBeDisabled()
    await userEvent.click(screen.getByRole('button', { name: 'Edit details' }))
    expect(screen.getByLabelText('Camera model')).toBeEnabled()
    expect(screen.getByLabelText('Camera model')).toHaveValue('Reconyx HC600')
  })

  it('pre-fills the details of each deployment with what its previous deployment says, overwritten with what its visit says', async () => {
    mockedApi.previousDeployments.mockResolvedValue({ results: { 'R0002-DONA_01': {
      revision: 1, deployment_id: 'R0001-DONA_01',
      deployment: { ...EMPTY_DEPLOYMENT_FIELDS, deployment_id: 'R0001-DONA_01', location_id: 'DONA_01', latitude: 1, longitude: 2, habitat: 'Pine forest', setup_by: 'Old team', camera_model: 'Old model' },
    } } })
    await toTheFolders()
    await next() // images → dates
    await toMoreDetailsSubstep()
    await openMore('DONA_01', /^Site/)

    const card = await screen.findByRole('region', { name: 'Pre-filled details' })
    await waitFor(() => expect(card).toHaveTextContent('Locked · Previous deployment (R0001-DONA_01) & Visit R0002'))
    expect(card).toHaveTextContent('Data comes from previous deployment R0001-DONA_01 and field work visit R0002')
    await waitFor(() => expect(screen.getByLabelText('Habitat')).toHaveValue('Pine forest'))       // what the visit does not say: the previous deployment's
    await waitFor(() => expect(screen.getByLabelText('Set up by')).toHaveValue('Ana'))             // the visit overwrites it (Old team)
    expect(screen.getByLabelText('Habitat')).toBeDisabled()
  })

  it('adds the checks against the visit, runs them with what each visit says, and links the visits once they are imported', async () => {
    await toTheFolders()
    await choose('SD card of DONA_01', 'B2')
    await next()
    await screen.findByText(/The revision is the one of the visits you chose/)
    await toMoreDetailsSubstep()
    await next() // dates → checks
    expect(await screen.findByRole('radiogroup', { name: 'How strict: The SD card is the one the visit left' })).toBeInTheDocument()
    expect(screen.getByRole('radiogroup', { name: 'How strict: The images are those the visit counted' })).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Run checks' }))
    await waitFor(() => expect(mockedApi.validateDeployment).toHaveBeenCalledTimes(2))
    const calls = mockedApi.validateDeployment.mock.calls
    expect(calls[0][3]).toEqual(expect.objectContaining({ visit: { left_session: 'R0002', left_sd: 'A13', collected_session: 'R0003', counted_photos: 10, sd_card: 'B2', collected_card_status: null, collected_battery_status: null } }))
    expect(calls[1][3]).toEqual(expect.objectContaining({ visit: { left_session: 'R0002', left_sd: 'B2', collected_session: 'R0003', counted_photos: 300, sd_card: null, collected_card_status: null, collected_battery_status: null } }))

    await nextFromChecks() // checks → prepare
    await userEvent.click(await screen.findByRole('button', { name: 'Prepare 2 deployments' }))
    expect(mockedApi.linkVisit).not.toHaveBeenCalled()   // a visit is closed by the deployment saved, not by one prepared
    await userEvent.click(await screen.findByRole('button', { name: 'Continue to review and save' }))
    await userEvent.click(screen.getByRole('button', { name: 'Save 2 deployments to my collection' }))
    await waitFor(() => expect(mockedApi.linkVisit).toHaveBeenCalledTimes(2))
    expect(mockedApi.linkVisit).toHaveBeenCalledWith('DONA', CLOSED[0].visit, 'R0002-DONA_01')
    expect(mockedApi.linkVisit).toHaveBeenCalledWith('DONA', CLOSED[1].visit, 'R0002-DONA_02')
  })

})

describe('ImportSessionPage, taken up after the page is reloaded (#413)', () => {
  /** Fills in the session up to the details, and closes the page, as a reload does; then opens it again. */
  async function reloadFromDetails() {
    await toDetails()
    const before = readImportDraft()!
    cleanup()
    render(<ImportSessionPage {...pageProps} />, { wrapper: Header })
    await pickProject()
    return before
  }

  it('offers the session left and takes it up with its folder, its visits and its details', async () => {
    const before = await reloadFromDetails()

    await userEvent.click(await screen.findByRole('button', { name: 'Resume it' }))

    expect(await screen.findByDisplayValue('/s')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Resume it' })).not.toBeInTheDocument()
    await waitFor(() => expect(readImportDraft()).toMatchObject({
      sessionDir: '/s', revision: before.revision, pickedVisits: before.pickedVisits, folderVisit: before.folderVisit, included: before.included, drafts: before.drafts,
    }))
    expect(mockedApi.scanSession).toHaveBeenCalledTimes(1)   // the folder is not read again
  })

  it('forgets a session that is discarded', async () => {
    await reloadFromDetails()

    await userEvent.click(await screen.findByRole('button', { name: 'Discard it' }))

    expect(screen.queryByRole('button', { name: 'Resume it' })).not.toBeInTheDocument()
    expect(readImportDraft()).toBeNull()
  })

  it('leaves out what was saved already', async () => {
    await toDetails()
    const draft = readImportDraft()!
    cleanup()
    writeImportDraft({ ...draft, saved: ['DONA_01'] })
    render(<ImportSessionPage {...pageProps} />, { wrapper: Header })
    await pickProject()

    await userEvent.click(await screen.findByRole('button', { name: 'Resume it' }))

    await screen.findByDisplayValue('/s')
    await waitFor(() => expect(readImportDraft()?.included).toEqual(['DONA_02']))
  })

  it('offers it again when the visits can not be read', async () => {
    await toDetails()
    cleanup()
    mockedApi.closedVisits.mockRejectedValue(new Error('down'))
    render(<ImportSessionPage {...pageProps} />, { wrapper: Header })
    await pickProject()

    await userEvent.click(await screen.findByRole('button', { name: 'Resume it' }))

    expect(await screen.findByRole('button', { name: 'Resume it' })).toBeInTheDocument()
    expect(readImportDraft()?.sessionDir).toBe('/s')
  })

  it('takes up the one visit left of several with its folder only', async () => {
    await toDetails()
    const draft = readImportDraft()!
    cleanup()
    writeImportDraft({ ...draft, saved: ['DONA_01'] })
    mockedApi.closedVisits.mockResolvedValue({ results: REVISION_3.slice(1, 2) })   // the visit of DONA_01 is closed by what was saved
    render(<ImportSessionPage {...pageProps} />, { wrapper: Header })
    await pickProject()

    await userEvent.click(await screen.findByRole('button', { name: 'Resume it' }))

    expect(await screen.findByDisplayValue('/s/DONA_02')).toBeInTheDocument()
    await waitFor(() => expect(readImportDraft()?.scan.deployments.map((d) => d.name)).toEqual(['DONA_02']))
  })

  it('takes it up once the visits can be read again', async () => {
    await toDetails()
    cleanup()
    mockedApi.closedVisits.mockRejectedValueOnce(new Error('down'))
    render(<ImportSessionPage {...pageProps} />, { wrapper: Header })
    await pickProject()
    await userEvent.click(await screen.findByRole('button', { name: 'Resume it' }))   // reads them again

    expect(await screen.findByDisplayValue('/s')).toBeInTheDocument()
  })

  it('forgets a session none of whose visits is left', async () => {
    await toDetails()
    cleanup()
    mockedApi.closedVisits.mockResolvedValue({ results: REVISION_3.slice(2) })
    render(<ImportSessionPage {...pageProps} />, { wrapper: Header })
    await pickProject()

    await userEvent.click(await screen.findByRole('button', { name: 'Resume it' }))

    expect(await screen.findByText(/there is nothing to take up/)).toBeInTheDocument()
    expect(readImportDraft()).toBeNull()
  })

  it('leaves unlinked the folder whose visit was cleared', async () => {
    await toDetails()
    const draft = readImportDraft()!
    cleanup()
    const { DONA_01: _cleared, ...folderVisit } = draft.folderVisit
    writeImportDraft({ ...draft, folderVisit })
    render(<ImportSessionPage {...pageProps} />, { wrapper: Header })
    await pickProject()

    await userEvent.click(await screen.findByRole('button', { name: 'Resume it' }))

    await screen.findByDisplayValue('/s')
    await waitFor(() => expect(Object.keys(readImportDraft()!.folderVisit)).toEqual(['DONA_02']))
  })

  it('takes up a session left with no visit ticked', async () => {
    await toDetails()
    const draft = readImportDraft()!
    cleanup()
    writeImportDraft({ ...draft, pickedVisits: [], folderVisit: {} })
    render(<ImportSessionPage {...pageProps} />, { wrapper: Header })
    await pickProject()

    await userEvent.click(await screen.findByRole('button', { name: 'Resume it' }))

    await waitFor(() => expect(screen.queryByRole('button', { name: 'Resume it' })).not.toBeInTheDocument())
    expect(screen.queryByText(/nothing to take up/)).not.toBeInTheDocument()
    expect(readImportDraft()?.pickedVisits).toEqual([])
    // ticked again, each folder is given its visit by itself
    await userEvent.click(screen.getByRole('checkbox', { name: /select all/i }))
    await waitFor(() => expect(Object.keys(readImportDraft()!.folderVisit)).toEqual(['DONA_01', 'DONA_02']))
  })

  it('does not carry what another import of the same folder saved', async () => {
    await toDetails()
    const draft = readImportDraft()!
    cleanup()
    writeImportDraft({ ...draft, saved: ['DONA_01'] })

    await toDetails()   // a new import of /s, without taking up the one left

    expect(readImportDraft()?.saved).toEqual([])
  })

  it('keeps nothing once every deployment is saved', async () => {
    await toDetails()
    await next() // more details → check details
    await nextFromChecks()
    await prepareAndSave()

    await waitFor(() => expect(readImportDraft()).toBeNull())
  })
})
