import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../api'
import { DEFAULT_PROJECT_CHANGED } from '../components/DefaultResearchProject'
import SetupWizardPage from './SetupWizardPage'

vi.mock('../api', () => ({ api: { getSettings: vi.fn(), listResearchProjects: vi.fn(), saveResearchProject: vi.fn(), setupTrappers: vi.fn(), setupRoles: vi.fn(), saveLocalLocation: vi.fn(), setupFieldItems: vi.fn(), setDefaultResearchProject: vi.fn(), setDataDir: vi.fn(), browseFolder: vi.fn(), trapperResearchProjects: vi.fn(), trapperLocations: vi.fn(), listLocalLocations: vi.fn() } }))
const mocked = vi.mocked(api)

beforeEach(() => {
  vi.clearAllMocks()
  mocked.getSettings.mockResolvedValue({ FIELDWORK: { trappers: [] }, DATA: { dir: '/home/ana/wildintel-uploader' } } as never)
  mocked.listLocalLocations.mockResolvedValue({ results: [] } as never)
  mocked.trapperLocations.mockResolvedValue({ results: [] } as never)
  mocked.setDataDir.mockResolvedValue({ dir: '/data/wild' })
  mocked.listResearchProjects.mockResolvedValue({ results: [] } as never)
  mocked.saveResearchProject.mockResolvedValue({} as never)
  mocked.setupTrappers.mockResolvedValue({ added: ['ana'], skipped: [] })
  mocked.setupRoles.mockResolvedValue({ added: [['Ana Pérez', 'contributor']] })
  mocked.saveLocalLocation.mockResolvedValue({} as never)
  mocked.setupFieldItems.mockResolvedValue({ added: ['CAM-001'], skipped: [] })
  mocked.setDefaultResearchProject.mockResolvedValue({ default_research_project: 'DONA' })
})

const next = () => userEvent.click(screen.getByRole('button', { name: /^Continue|^Review/ }))
const skip = async () => userEvent.click(await screen.findByRole('button', { name: 'Skip this step' }))

async function project() {
  await userEvent.type(screen.getByLabelText('Acronym *'), 'DONA')
  await userEvent.type(screen.getByLabelText('Name *'), 'Doñana')
  if (!screen.queryByRole('button', { name: /^Configure optional entities/ })) {   // with the first research project, the data folder comes first: kept as it is
    await next()
    await screen.findByLabelText('Data folder')
  }
  await userEvent.click(await screen.findByRole('button', { name: /^Configure optional entities/ }))
}

describe('SetupWizardPage', () => {
  it('asks for the research project first and will not go on while its acronym is not valid', async () => {
    render(<SetupWizardPage onBack={vi.fn()} />)
    expect(screen.getByRole('button', { name: /^Continue/ })).toBeDisabled()

    await userEvent.type(screen.getByLabelText('Acronym *'), 'a b')
    await userEvent.type(screen.getByLabelText('Name *'), 'Doñana')
    expect(screen.getByRole('button', { name: /^Continue/ })).toBeDisabled()
    expect(screen.getByText(/Only letters, digits/)).toBeInTheDocument()
  })

  it('takes the research project from TRAPPER, and keeps it linked to it (#306)', async () => {
    mocked.trapperResearchProjects.mockRejectedValueOnce(new Error('No TRAPPER account.')).mockResolvedValue({ results: [
      { pk: 3, name: 'A project with no short name', acronym: null }, { pk: 7, name: 'Tatra mountains', acronym: 'TATR' },
    ] } as never)
    render(<SetupWizardPage onBack={vi.fn()} />)
    await userEvent.click(screen.getByRole('button', { name: 'Import from TRAPPER' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('No TRAPPER account. Check the TRAPPER account in the settings')
    await userEvent.click(screen.getByRole('button', { name: 'Refresh' }))

    await userEvent.click(await screen.findByRole('combobox', { name: 'Research project in TRAPPER' }))
    await userEvent.click(screen.getByRole('option', { name: /no short name/ }))
    expect(screen.getByRole('alert')).toHaveTextContent('has no acronym of 3 to 10 characters')
    await userEvent.click(screen.getByRole('combobox', { name: 'Research project in TRAPPER' }))
    await userEvent.click(screen.getByRole('option', { name: /TATR/ }))

    expect(screen.getByLabelText('Acronym *')).toHaveValue('TATR')
    expect(screen.getByLabelText('Acronym *')).toHaveAttribute('readonly')
    await userEvent.click(screen.getByRole('button', { name: 'Enter manually', pressed: false }))
    expect(screen.getByLabelText('Acronym *')).toHaveValue('TATR')
    expect(screen.getByLabelText('Acronym *')).not.toHaveAttribute('readonly')
    expect(screen.getByText(/not linked to TRAPPER/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Import from TRAPPER', pressed: false }))
    await next()
    await screen.findByLabelText('Data folder')
    await userEvent.click(await screen.findByRole('button', { name: /^Finish setup/ }))
    expect(await screen.findByRole('table', { name: 'Plan' })).toHaveTextContent('TATR — Tatra mountains (from TRAPPER)')
    await userEvent.click(screen.getByRole('button', { name: 'Create it' }))
    await screen.findByText('The initial setup is done')
    expect(mocked.saveResearchProject).toHaveBeenCalledWith(expect.objectContaining({ acronym: 'TATR', name: 'Tatra mountains', trapper_pk: 7 }))
  })

  it('imports the locations of the project taken from TRAPPER, and leaves the ones it had already (#306)', async () => {
    mocked.listResearchProjects.mockResolvedValue({ results: [{ acronym: 'TATR', trapper_pk: 7 }] } as never)
    mocked.listLocalLocations.mockResolvedValue({ results: [{ location_id: 'T_01' }] } as never)
    mocked.trapperResearchProjects.mockResolvedValue({ results: [{ pk: 7, name: 'Tatra mountains', acronym: 'TATR' }] } as never)
    mocked.trapperLocations.mockResolvedValue({ results: [
      { pk: 1, location_id: 'T_01', name: null, latitude: 49.2, longitude: 19.9, timezone: 'Europe/Warsaw' },
      { pk: 2, location_id: 'T_02', name: 'Pass', latitude: 49.3, longitude: 20.0, timezone: 'Europe/Warsaw' },
      { pk: 3, location_id: 'T_03', name: null, latitude: null, longitude: null, timezone: null },
    ] } as never)
    render(<SetupWizardPage onBack={vi.fn()} />)
    await userEvent.click(screen.getByRole('button', { name: 'Import from TRAPPER' }))
    await userEvent.click(await screen.findByRole('combobox', { name: 'Research project in TRAPPER' }))
    await userEvent.click(screen.getByRole('option', { name: /TATR/ }))
    await userEvent.click(await screen.findByRole('button', { name: /^Configure optional entities/ }))
    await skip()   // trappers
    await next()   // no trappers to give a role to

    await userEvent.click(await screen.findByRole('button', { name: 'From TRAPPER' }))
    expect(mocked.trapperLocations).toHaveBeenCalledWith(expect.anything(), 7)
    expect(await screen.findByRole('checkbox', { name: /T_03/ })).toBeDisabled()   // it has no coordinates
    expect(screen.getByText('UTC (TRAPPER has none)')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('checkbox', { name: /T_01/ }))
    await userEvent.click(screen.getByRole('checkbox', { name: /T_02/ }))
    await userEvent.click(screen.getByRole('button', { name: 'Import selected' }))
    expect(screen.getByRole('table', { name: 'The locations entered' })).toHaveTextContent('T_02Pass49.320Europe/WarsawNo')
    expect(screen.queryByRole('checkbox', { name: /T_02/ })).not.toBeInTheDocument()
    await next()
    await skip()   // cameras
    await skip()   // SD cards
    await userEvent.click(await screen.findByRole('button', { name: 'Create it' }))
    await screen.findByText('The initial setup is done')
    expect(screen.getByText('Locations kept already — left as they are')).toBeInTheDocument()
    expect(mocked.saveLocalLocation).toHaveBeenCalledTimes(1)
    expect(mocked.saveLocalLocation).toHaveBeenCalledWith('TATR', expect.objectContaining({ location_id: 'T_02', trapper_pk: 2, timezone: 'Europe/Warsaw' }))
  })

  it('waits for a refresh of TRAPPER, and lets go of what was taken when its server changes (#306)', async () => {
    let answer: (found: unknown) => void = () => {}
    mocked.getSettings.mockResolvedValue({ TRAPPER: { base_url: 'https://a.example' } } as never)
    mocked.trapperResearchProjects.mockResolvedValueOnce({ results: [{ pk: 7, name: 'Tatra mountains', acronym: 'TATR' }] } as never)
      .mockImplementationOnce(() => new Promise((resolve) => { answer = resolve }) as never).mockRejectedValueOnce(new Error('Down.'))
    render(<SetupWizardPage onBack={vi.fn()} />)
    await userEvent.click(screen.getByRole('button', { name: 'Import from TRAPPER' }))
    await userEvent.click(await screen.findByRole('combobox', { name: 'Research project in TRAPPER' }))
    await userEvent.click(screen.getByRole('option', { name: /TATR/ }))
    await waitFor(() => expect(screen.getByRole('button', { name: 'Continue' })).toBeEnabled())

    await userEvent.click(screen.getByRole('button', { name: 'Refresh' }))
    expect(screen.getByRole('button', { name: 'Continue' })).toBeDisabled()
    await act(async () => answer({ results: [{ pk: 7, name: 'Tatra mountains', acronym: 'TATR' }] }))
    expect(screen.getByRole('button', { name: 'Continue' })).toBeEnabled()

    await userEvent.click(screen.getByRole('button', { name: 'Refresh' }))   // one that fails confirms nothing
    expect(await screen.findByRole('alert')).toHaveTextContent('Down.')
    expect(screen.getByRole('button', { name: 'Continue' })).toBeDisabled()

    mocked.getSettings.mockResolvedValue({ TRAPPER: { base_url: 'https://b.example' } } as never)
    await act(async () => { window.dispatchEvent(new Event(DEFAULT_PROJECT_CHANGED)) })
    expect(await screen.findByRole('alert')).toHaveTextContent('The TRAPPER server changed')
    expect(screen.getByLabelText('Acronym *')).toHaveValue('')
    expect(screen.getByRole('button', { name: 'Continue' })).toBeDisabled()
  })

  it('lets go of the old TRAPPER server too after a project that could not be kept (#306)', async () => {
    mocked.getSettings.mockResolvedValue({ TRAPPER: { base_url: 'https://a.example' }, DATA: { dir: '/data' } } as never)
    mocked.trapperResearchProjects.mockResolvedValue({ results: [{ pk: 7, name: 'Tatra mountains', acronym: 'TATR' }] } as never)
    mocked.saveResearchProject.mockRejectedValueOnce(new Error('No disk.'))
    render(<SetupWizardPage onBack={vi.fn()} />)
    await userEvent.click(screen.getByRole('button', { name: 'Import from TRAPPER' }))
    await userEvent.click(await screen.findByRole('combobox', { name: 'Research project in TRAPPER' }))
    await userEvent.click(screen.getByRole('option', { name: /TATR/ }))
    await next()
    await userEvent.click(await screen.findByRole('button', { name: /^Finish setup/ }))
    await userEvent.click(await screen.findByRole('button', { name: 'Create it' }))
    await screen.findByText('The research project could not be kept')

    mocked.getSettings.mockResolvedValue({ TRAPPER: { base_url: 'https://b.example' }, DATA: { dir: '/data' } } as never)
    await act(async () => { window.dispatchEvent(new Event(DEFAULT_PROJECT_CHANGED)) })
    expect(await screen.findByRole('alert')).toHaveTextContent('The TRAPPER server changed')
    expect(screen.getByLabelText('Acronym *')).toHaveValue('')
    expect(screen.queryByRole('button', { name: 'Back to the review' })).not.toBeInTheDocument()
  })

  it('enters the trappers by hand or from a dropped CSV file, and lists them in a table', async () => {
    render(<SetupWizardPage onBack={vi.fn()} />)
    await project()
    const table = screen.getByRole('table', { name: 'The trappers entered' })
    expect(table).toHaveTextContent('None added yet')

    await userEvent.click(screen.getByRole('button', { name: 'Import from CSV' }))
    expect(screen.getByLabelText('Username *')).not.toBeVisible()
    fireEvent.drop(screen.getByText('Drop your CSV file here'), { dataTransfer: { files: [new File(['username,name\nana,Ana Pérez\n'], 't.csv')] } })
    expect(await screen.findByText('1 trapper entered from t.csv.')).toBeInTheDocument()
    expect(table).toHaveTextContent('anaAna Pérez——')
    await userEvent.click(screen.getByRole('button', { name: 'Remove ana' }))
    expect(table).toHaveTextContent('None added yet')
  })

  it('takes the capacity of a card as GB when only a number is given', async () => {
    render(<SetupWizardPage onBack={vi.fn()} />)
    await project(); await skip(); await next(); await skip(); await skip()
    await userEvent.type(await screen.findByLabelText('Label *'), '7b')
    await userEvent.click(screen.getByRole('button', { name: '64 GB' }))
    await userEvent.click(screen.getByRole('button', { name: 'Add SD card' }))
    expect(screen.getByRole('table', { name: 'The SD cards entered' })).toHaveTextContent('7b—64 GB')
  })

  it('does not enter the same trapper twice from one file', async () => {
    render(<SetupWizardPage onBack={vi.fn()} />)
    await project()
    await userEvent.upload(screen.getByLabelText('CSV file of trappers'), new File(['username,name\nana,Ana Pérez\nana,Ana Pérez\n'], 't.csv', { type: 'text/csv' }))

    expect(await screen.findByText('1 trapper entered from t.csv.')).toBeInTheDocument()
    expect(screen.getByText(/Row 3: There is a trapper with the username ana already/)).toBeInTheDocument()
    expect(screen.getByText('1 record')).toBeInTheDocument()
  })

  it('takes the new name on a refresh, keeps what was changed by hand, and does not link a project that was here already (#306)', async () => {
    mocked.listResearchProjects.mockResolvedValue({ results: [{ acronym: 'TATR', trapper_pk: null }] } as never)
    mocked.trapperResearchProjects.mockResolvedValueOnce({ results: [{ pk: 7, name: 'Old name', acronym: 'TATR' }] } as never)
      .mockResolvedValue({ results: [{ pk: 7, name: 'New name', acronym: 'TATR' }] } as never)
    render(<SetupWizardPage onBack={vi.fn()} />)
    await userEvent.click(screen.getByRole('button', { name: 'Import from TRAPPER' }))
    await userEvent.click(await screen.findByRole('combobox', { name: 'Research project in TRAPPER' }))
    await userEvent.click(screen.getByRole('option', { name: /TATR/ }))
    await userEvent.click(screen.getByRole('button', { name: 'Refresh' }))
    await waitFor(() => expect(screen.getByLabelText('Name *')).toHaveValue('New name'))

    await userEvent.click(screen.getByRole('button', { name: 'Enter manually', pressed: false }))
    await userEvent.type(screen.getByLabelText('Name *'), ' (mine)')
    await userEvent.click(screen.getByRole('button', { name: 'Import from TRAPPER', pressed: false }))
    await userEvent.click(screen.getByRole('button', { name: 'Enter manually', pressed: false }))
    expect(screen.getByLabelText('Name *')).toHaveValue('New name (mine)')

    await userEvent.click(screen.getByRole('button', { name: 'Import from TRAPPER', pressed: false }))
    await userEvent.click(await screen.findByRole('button', { name: /^Finish setup/ }))
    await userEvent.click(await screen.findByRole('button', { name: 'Create it' }))
    expect(await screen.findByText(/has not been linked to TRAPPER/)).toBeInTheDocument()
    expect(screen.queryByText('The research project could not be kept')).not.toBeInTheDocument()
  })

  it('refuses an email the server refuses, and keeps under the acronym of a project that was here already', async () => {
    mocked.listResearchProjects.mockResolvedValue({ results: [{ acronym: 'DONA' }] } as never)
    render(<SetupWizardPage onBack={vi.fn()} />)
    await userEvent.type(screen.getByLabelText('Acronym *'), 'dona')
    await userEvent.type(screen.getByLabelText('Name *'), 'Doñana')
    await userEvent.click(await screen.findByRole('button', { name: /^Configure optional entities/ }))
    await userEvent.type(screen.getByLabelText('Username *'), 'ana')
    await userEvent.type(screen.getByLabelText('Full name *'), 'Ana Pérez')
    await userEvent.type(screen.getByLabelText('Email'), 'ana@es')
    await userEvent.click(screen.getByRole('button', { name: 'Add trapper' }))
    expect(screen.getByRole('alert')).toHaveTextContent('ana@es is not an email address.')
    await userEvent.clear(screen.getByLabelText('Email'))
    await next()
    await userEvent.click(await screen.findByRole('button', { name: 'Add role' }))
    await next(); await skip(); await skip(); await skip()
    await userEvent.click(await screen.findByRole('button', { name: 'Create it' }))
    await screen.findByText('The initial setup is done')
    expect(mocked.setupRoles).toHaveBeenCalledWith('DONA', expect.anything())
    expect(mocked.setDefaultResearchProject).toHaveBeenCalledWith('DONA')
  })

  it('collects everything without keeping anything, says what is going to be done, does it and says what was done', async () => {
    const onRegisterVisit = vi.fn(), onBack = vi.fn(), onMainMenu = vi.fn()
    render(<SetupWizardPage onBack={onBack} onMainMenu={onMainMenu} onRegisterVisit={onRegisterVisit} />)
    await project()

    await userEvent.type(await screen.findByLabelText('Username *'), 'ana')
    await userEvent.type(screen.getByLabelText('Full name *'), 'Ana Pérez')
    await userEvent.click(screen.getByRole('button', { name: 'Add trapper' }))
    expect(screen.getByRole('table', { name: 'The trappers entered' })).toHaveTextContent('Ana Pérez')
    await next()

    await userEvent.click(await screen.findByRole('button', { name: 'Add role' }))
    await next()

    await userEvent.type(await screen.findByLabelText('Location id *'), 'DONA_01')
    await userEvent.type(screen.getByLabelText('Latitude *'), '37.1')
    await userEvent.type(screen.getByLabelText('Longitude *'), '-6.5')
    await userEvent.click(screen.getByRole('button', { name: 'Add location' }))
    await next()

    await userEvent.type(await screen.findByLabelText('Label *'), 'CAM-001')
    await userEvent.click(screen.getByRole('button', { name: 'Add camera' }))
    await next()
    await skip()   // the SD cards

    // the review: nothing was kept yet
    const plan = await screen.findByRole('table', { name: 'Plan' })
    expect(plan).toHaveTextContent('DONA — Doñana')
    expect(plan).toHaveTextContent('Ana Pérez · Contributor')
    expect(plan).toHaveTextContent('DONA_01')
    expect(mocked.saveResearchProject).not.toHaveBeenCalled()
    expect(mocked.setupTrappers).not.toHaveBeenCalled()

    await userEvent.click(screen.getByRole('button', { name: 'Create it' }))

    expect(await screen.findByText('The initial setup is done')).toBeInTheDocument()
    expect(mocked.saveResearchProject).toHaveBeenCalledWith(expect.objectContaining({ acronym: 'DONA', name: 'Doñana' }))
    expect(mocked.setupTrappers).toHaveBeenCalledWith([{ username: 'ana', name: 'Ana Pérez', affiliation: undefined, email: undefined }])
    expect(mocked.setupRoles).toHaveBeenCalledWith('DONA', [{ trapper: 'Ana Pérez', role: 'contributor' }])
    expect(mocked.saveLocalLocation).toHaveBeenCalledWith('DONA', expect.objectContaining({ location_id: 'DONA_01', latitude: 37.1, longitude: -6.5, timezone: 'UTC', status: 'pending' }))
    expect(mocked.setupFieldItems).toHaveBeenCalledWith('DONA', 'cameras', [{ label: 'CAM-001', camera_id: undefined, camera_model: undefined }])
    expect(mocked.setDefaultResearchProject).toHaveBeenCalledWith('DONA')
    const summary = screen.getByRole('table', { name: 'Summary' })
    expect(summary).toHaveTextContent('DONA created')
    expect(summary).toHaveTextContent('Trappers addedAna Pérez')
    expect(summary).toHaveTextContent('Locations addedDONA_01')

    await userEvent.click(screen.getByRole('button', { name: 'Register the visits' }))
    expect(onRegisterVisit).toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: 'Back to Utilities' }))
    await userEvent.click(screen.getByRole('button', { name: 'Back to the main menu' }))
    expect(onBack).toHaveBeenCalled(); expect(onMainMenu).toHaveBeenCalled()
  })

  it('leaves as it is a research project that is kept already, and says the things that could not be kept', async () => {
    mocked.listResearchProjects.mockResolvedValue({ results: [{ acronym: 'dona', name: 'Old' }] } as never)
    mocked.saveLocalLocation.mockRejectedValue(new Error('The location DONA_01 is kept already.'))
    render(<SetupWizardPage onBack={vi.fn()} />)
    await project()
    await skip(); await next()   // trappers; and there is no one for the roles
    await userEvent.type(await screen.findByLabelText('Location id *'), 'DONA_01')
    await userEvent.type(screen.getByLabelText('Latitude *'), '37.1')
    await userEvent.type(screen.getByLabelText('Longitude *'), '-6.5')
    await userEvent.click(screen.getByRole('button', { name: 'Add location' }))
    await next(); await skip(); await skip()
    await userEvent.click(await screen.findByRole('button', { name: 'Create it' }))

    expect(await screen.findByText('The initial setup is done, with some problems')).toBeInTheDocument()
    expect(mocked.saveResearchProject).not.toHaveBeenCalled()
    expect(screen.getByRole('table', { name: 'Summary' })).toHaveTextContent('dona was kept already — left as it is')   // as it is kept
    expect(screen.getByRole('list', { name: 'Problems' })).toHaveTextContent('DONA_01: The location DONA_01 is kept already.')
  })

  it('stops when the research project cannot be kept: nothing hangs from it', async () => {
    mocked.saveResearchProject.mockRejectedValue(new Error('The collections folder cannot be written.'))
    render(<SetupWizardPage onBack={vi.fn()} />)
    await project()
    await userEvent.type(await screen.findByLabelText('Username *'), 'ana')
    await userEvent.type(screen.getByLabelText('Full name *'), 'Ana')
    await userEvent.click(screen.getByRole('button', { name: 'Add trapper' }))
    await next(); await next(); await skip(); await skip(); await skip()
    await userEvent.click(await screen.findByRole('button', { name: 'Create it' }))

    expect(await screen.findByText('The research project could not be kept')).toBeInTheDocument()
    expect(mocked.setupTrappers).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: 'Back to the review' }))
    expect(await screen.findByRole('button', { name: 'Create it' })).toBeInTheDocument()
  })

  it('imports the trappers from a CSV file and lets one that was entered be taken out', async () => {
    render(<SetupWizardPage onBack={vi.fn()} />)
    await project()
    const csv = new File(['username,full name,affiliation\nana,Ana Pérez,UHU\nluis,Luis,\n,Nobody,\n'], 'trappers.csv', { type: 'text/csv' })
    await userEvent.upload(await screen.findByLabelText('CSV file of trappers'), csv)

    expect(await screen.findByText('2 trappers entered from trappers.csv.')).toBeInTheDocument()
    expect(screen.getByText(/Row 4: no username/)).toBeInTheDocument()
    expect(mocked.setupTrappers).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: 'Remove luis' }))
    expect(screen.getByRole('table', { name: 'The trappers entered' })).not.toHaveTextContent('Luis')
  })

  it('refuses a site with coordinates out of range, and one entered twice', async () => {
    render(<SetupWizardPage onBack={vi.fn()} />)
    await project(); await skip(); await next()
    await userEvent.type(await screen.findByLabelText('Location id *'), 'DONA_01')
    await userEvent.type(screen.getByLabelText('Latitude *'), '95')
    await userEvent.type(screen.getByLabelText('Longitude *'), '-6.5')
    await userEvent.click(screen.getByRole('button', { name: 'Add location' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('The coordinates must lie within')

    await userEvent.clear(screen.getByLabelText('Latitude *'))
    await userEvent.type(screen.getByLabelText('Latitude *'), '37')
    await userEvent.click(screen.getByRole('button', { name: 'Add location' }))
    await userEvent.type(screen.getByLabelText('Location id *'), 'dona_01')
    await userEvent.type(screen.getByLabelText('Latitude *'), '37')
    await userEvent.type(screen.getByLabelText('Longitude *'), '-6')
    await userEvent.click(screen.getByRole('button', { name: 'Add location' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('There is a location dona_01 already.')
  })

  it('asks whether the cameras of a site ignore summer time — not when the timezone is UTC, which has none', async () => {
    render(<SetupWizardPage onBack={vi.fn()} />)
    await project(); await skip(); await next()
    const ignore = await screen.findByLabelText(/The cameras here ignore summer time/)
    expect(ignore).toBeDisabled()                                   // UTC, the default
    expect(screen.getByText('Summer time is not applied in UTC.')).toBeInTheDocument()

    await userEvent.clear(screen.getByLabelText('Timezone *'))
    await userEvent.type(screen.getByLabelText('Timezone *'), 'Europe/Madrid')
    expect(ignore).toBeEnabled()
    await userEvent.click(ignore)
    await userEvent.type(screen.getByLabelText('Location id *'), 'DONA_01')
    await userEvent.type(screen.getByLabelText('Latitude *'), '37.1')
    await userEvent.type(screen.getByLabelText('Longitude *'), '-6.5')
    await userEvent.click(screen.getByRole('button', { name: 'Add location' }))
    await next(); await skip(); await skip()
    await userEvent.click(await screen.findByRole('button', { name: 'Create it' }))

    await screen.findByText('The initial setup is done')
    expect(mocked.saveLocalLocation).toHaveBeenCalledWith('DONA', expect.objectContaining({ location_id: 'DONA_01', timezone: 'Europe/Madrid', ignore_dst: true }))
  })

  it('asks for the data folder after the research project: keeping the current one changes nothing, another is kept before the project', async () => {
    render(<SetupWizardPage onBack={vi.fn()} />)
    await userEvent.type(screen.getByLabelText('Acronym *'), 'DONA')
    await userEvent.type(screen.getByLabelText('Name *'), 'Doñana')
    await next()
    await waitFor(() => expect(screen.getByLabelText('Data folder')).toHaveValue('/home/ana/wildintel-uploader'))   // the one Camtrap Flow proposes, already there

    await userEvent.clear(screen.getByLabelText('Data folder'))
    expect(screen.getByRole('button', { name: /^Finish setup/ })).toBeDisabled()
    expect(screen.getByRole('button', { name: /^Configure optional entities/ })).toBeDisabled()   // a folder is needed
    await userEvent.type(screen.getByLabelText('Data folder'), 'relative/folder')
    expect(screen.getByText('An absolute path (or one starting with ~).')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /^Finish setup/ })).toBeDisabled()
    expect(screen.getByRole('button', { name: /^Configure optional entities/ })).toBeDisabled()
    await userEvent.clear(screen.getByLabelText('Data folder'))
    await userEvent.type(screen.getByLabelText('Data folder'), '/data/wild')
    await userEvent.click(screen.getByRole('button', { name: /^Configure optional entities/ }))
    await skip(); await next()   // trappers; and there is no one for the roles
    await skip(); await skip(); await skip()   // locations, cameras, cards
    await userEvent.click(await screen.findByRole('button', { name: 'Create it' }))

    expect(await screen.findByText('The initial setup is done')).toBeInTheDocument()
    expect(mocked.setDataDir).toHaveBeenCalledWith('/data/wild')
    expect(mocked.setDataDir.mock.invocationCallOrder[0]).toBeLessThan(mocked.saveResearchProject.mock.invocationCallOrder[0])
    expect(screen.getByRole('table', { name: 'Summary' })).toHaveTextContent('Data folder/data/wild')
  })

  it('does not touch the data folder when it is left as it is', async () => {
    render(<SetupWizardPage onBack={vi.fn()} />)
    await project()
    await skip(); await next()
    await skip(); await skip(); await skip()
    await userEvent.click(await screen.findByRole('button', { name: 'Create it' }))
    await screen.findByText('The initial setup is done')
    expect(mocked.setDataDir).not.toHaveBeenCalled()
  })

  it('says that the research project and the data folder are required, and no other step', async () => {
    render(<SetupWizardPage onBack={vi.fn()} />)
    expect(screen.getAllByText('Required')).toHaveLength(2)
    for (const title of [/The research project/, /The data folder/]) expect(screen.getByRole('heading', { name: title }).parentElement).toHaveTextContent('Required')
  })

  it('lets the optional steps be skipped from the data folder: it goes to the review, and nothing optional is kept', async () => {
    render(<SetupWizardPage onBack={vi.fn()} />)
    await userEvent.type(screen.getByLabelText('Acronym *'), 'DONA')
    await userEvent.type(screen.getByLabelText('Name *'), 'Doñana')
    await next()
    await screen.findByLabelText('Data folder')
    expect(screen.getByText(/Steps 3–7 are optional/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: /^Finish setup/ }))

    expect(await screen.findByRole('table', { name: 'Plan' })).toHaveTextContent('Data folder/home/ana/wildintel-uploader')
    await userEvent.click(screen.getByRole('button', { name: 'Create it' }))
    expect(await screen.findByText('The initial setup is done')).toBeInTheDocument()
    expect(mocked.saveResearchProject).toHaveBeenCalledTimes(1)
    for (const call of [mocked.setupTrappers, mocked.setupRoles, mocked.saveLocalLocation, mocked.setupFieldItems, mocked.setDataDir]) expect(call).not.toHaveBeenCalled()
  })

  it('goes back from the review to where it came from: the data folder when the optional steps were skipped, the last of them when they were not', async () => {
    render(<SetupWizardPage onBack={vi.fn()} />)
    await userEvent.type(screen.getByLabelText('Acronym *'), 'DONA')
    await userEvent.type(screen.getByLabelText('Name *'), 'Doñana')
    await next()
    await screen.findByLabelText('Data folder')
    await userEvent.click(screen.getByRole('button', { name: /^Finish setup/ }))
    await userEvent.click(await screen.findByRole('button', { name: 'Back' }))
    expect(await screen.findByLabelText('Data folder')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: /^Configure optional entities/ }))
    await skip(); await next()
    await skip(); await skip(); await skip()
    await userEvent.click(await screen.findByRole('button', { name: 'Back' }))
    expect(await screen.findByRole('button', { name: 'Skip this step' })).toBeInTheDocument()   // the SD cards, the last of the optional steps
  })

  it('says of each optional step that it is optional, and where else it can be given', async () => {
    render(<SetupWizardPage onBack={vi.fn()} />)
    await project()
    expect(screen.getByRole('heading', { name: 'The trappers' }).parentElement).toHaveTextContent('Optional · From visits CSV or Settings')
    expect(screen.getAllByText(/^Optional · /)).toHaveLength(5)
    expect(screen.getByRole('heading', { name: 'Their roles in the research project' }).parentElement).toHaveTextContent('Optional · In Settings')
    expect(screen.queryByText('Required')).not.toBeInTheDocument()   // the research project and the data folder are done
  })

  it('does not ask for the data folder when there are research projects already: it is the same for all of them', async () => {
    mocked.listResearchProjects.mockResolvedValue({ results: [{ acronym: 'TATR' }] } as never)
    render(<SetupWizardPage onBack={vi.fn()} />)
    await userEvent.type(screen.getByLabelText('Acronym *'), 'DONA')
    await userEvent.type(screen.getByLabelText('Name *'), 'Doñana')

    expect((await screen.findByText(/the same for every research project/)).parentElement).toHaveTextContent('/home/ana/wildintel-uploader/DONA')
    expect(screen.queryByLabelText('Data folder')).not.toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'The data folder' })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: /^Configure optional entities \(2–6\)/ })).toBeInTheDocument()   // the steps are numbered without it
    await userEvent.click(screen.getByRole('button', { name: /^Finish setup/ }))
    await userEvent.click(await screen.findByRole('button', { name: 'Create it' }))

    expect(await screen.findByText('The initial setup is done')).toBeInTheDocument()
    expect(mocked.setDataDir).not.toHaveBeenCalled()
    expect(mocked.saveResearchProject).toHaveBeenCalledTimes(1)
  })

  it('opens again a step already passed, with what was entered, until the setup is made: the review comes back after going through the steps', async () => {
    render(<SetupWizardPage onBack={vi.fn()} />)
    await userEvent.type(screen.getByLabelText('Acronym *'), 'DONA')
    await userEvent.type(screen.getByLabelText('Name *'), 'Doñana')
    await next()
    await screen.findByLabelText('Data folder')
    await userEvent.click(screen.getByRole('button', { name: /^Finish setup/ }))
    expect(await screen.findByRole('table', { name: 'Plan' })).toHaveTextContent('DONA — Doñana')

    await userEvent.click(screen.getByRole('button', { name: 'Edit The research project' }))
    expect(screen.queryByRole('table', { name: 'Plan' })).not.toBeInTheDocument()
    expect(screen.getByLabelText('Acronym *')).toHaveValue('DONA')   // what was entered is there
    await userEvent.clear(screen.getByLabelText('Name *'))
    await userEvent.type(screen.getByLabelText('Name *'), 'Doñana Park')
    await next()
    await userEvent.click(await screen.findByRole('button', { name: /^Finish setup/ }))

    expect(await screen.findByRole('table', { name: 'Plan' })).toHaveTextContent('DONA — Doñana Park')
    await userEvent.click(screen.getByRole('button', { name: 'Create it' }))
    await screen.findByText('The initial setup is done')
    expect(mocked.saveResearchProject).toHaveBeenCalledWith(expect.objectContaining({ name: 'Doñana Park' }))
    expect(screen.queryByRole('button', { name: 'Edit The research project' })).not.toBeInTheDocument()   // once it is made, it is not changed from here
  })

  it('opens again an optional step passed, and keeps what it had', async () => {
    render(<SetupWizardPage onBack={vi.fn()} />)
    await project()
    await skip(); await next()   // trappers; and there is no one for the roles
    await userEvent.click(await screen.findByRole('button', { name: 'Edit The trappers' }))
    expect(await screen.findByLabelText('Username *')).toBeInTheDocument()
    expect(screen.queryByLabelText('Location id *')).not.toBeInTheDocument()   // the ones after it wait again
  })

  it('says Skipped, not Completed, of an optional step that was left out', async () => {
    render(<SetupWizardPage onBack={vi.fn()} />)
    await userEvent.type(screen.getByLabelText('Acronym *'), 'DONA')
    await userEvent.type(screen.getByLabelText('Name *'), 'Doñana')
    await next()
    await screen.findByLabelText('Data folder')
    await userEvent.click(screen.getByRole('button', { name: /^Finish setup/ }))
    await screen.findByRole('table', { name: 'Plan' })

    expect(screen.getAllByText('Skipped')).toHaveLength(5)   // the trappers, the roles, the locations, the cameras and the SD cards
    expect(screen.getAllByText('Completed')).toHaveLength(2)   // the research project and the data folder
  })

  it('adds the trapper typed and not added when going on, and says so when it is not complete: what is typed is not lost', async () => {
    render(<SetupWizardPage onBack={vi.fn()} />)
    await project()
    await userEvent.type(await screen.findByLabelText('Username *'), 'luis')
    await next()
    expect(screen.getByRole('alert')).toHaveTextContent('You typed a trapper but did not add it')
    expect(screen.getByLabelText('Username *')).toHaveValue('luis')   // still on the step, with what was typed

    await userEvent.type(screen.getByLabelText('Full name *'), 'Luis Gómez')
    await next()
    expect(await screen.findByText('1 trapper entered: Luis Gómez')).toBeInTheDocument()   // the summary of the step passed
    await userEvent.click(await screen.findByRole('button', { name: 'Add role' }))   // the roles step: the trapper is one to give a role to
  })

  it('empties the form after a trapper is added and lists the ones added, to add the next', async () => {
    render(<SetupWizardPage onBack={vi.fn()} />)
    await project()
    for (const [user, full] of [['ana', 'Ana Pérez'], ['luis', 'Luis Gómez']]) {
      await userEvent.type(await screen.findByLabelText('Username *'), user)
      await userEvent.type(screen.getByLabelText('Full name *'), full)
      await userEvent.click(screen.getByRole('button', { name: 'Add trapper' }))
      expect(screen.getByLabelText('Username *')).toHaveValue('')
    }
    expect(screen.getByText('2 records')).toBeInTheDocument()
    expect(screen.getByRole('table', { name: 'The trappers entered' })).toHaveTextContent('Ana Pérez')
    expect(screen.getByRole('table', { name: 'The trappers entered' })).toHaveTextContent('Luis Gómez')
  })

  it('says in the review that the data folder is the same for every research project when it is not asked for', async () => {
    mocked.listResearchProjects.mockResolvedValue({ results: [{ acronym: 'TATR' }] } as never)
    render(<SetupWizardPage onBack={vi.fn()} />)
    expect(await screen.findByText('Create a research project. The rest is optional.')).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('Acronym *'), 'DONA')
    await userEvent.type(screen.getByLabelText('Name *'), 'Doñana')
    await userEvent.click(await screen.findByRole('button', { name: /^Finish setup/ }))
    expect(await screen.findByRole('table', { name: 'Plan' })).toHaveTextContent('it is changed in Settings › General')
  })
})
