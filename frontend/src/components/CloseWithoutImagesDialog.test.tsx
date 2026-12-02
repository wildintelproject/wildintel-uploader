import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../api'
import CloseWithoutImagesDialog from './CloseWithoutImagesDialog'

vi.mock('../api', () => ({ api: { closeWithoutImages: vi.fn() } }))
const mockedApi = vi.mocked(api)
const visit = { location_id: 'DONA_0043', session: 'R0041', date: '2026-06-01', time: '09:00:00', actions: ['Installation'] } as never

beforeEach(() => { vi.clearAllMocks() })

describe('CloseWithoutImagesDialog', () => {
  it('asks for the reason before it can close, and asks for the note when the reason is another one', async () => {
    mockedApi.closeWithoutImages.mockResolvedValue({ ...(visit as object), no_images: 'other' } as never)
    const onDone = vi.fn()
    render(<CloseWithoutImagesDialog researchProjectId="DONA" visit={visit} deployment="R0041-DONA_0043" onDone={onDone} onCancel={vi.fn()} />)
    const close = screen.getByRole('button', { name: 'Close with no images' })
    expect(close).toBeDisabled()
    await userEvent.selectOptions(screen.getByLabelText('Why are there no images?'), 'other')
    expect(screen.getByLabelText('Note (required)')).toBeInTheDocument()
    expect(close).toBeDisabled()                                                      // "Other" says nothing without the note
    await userEvent.type(screen.getByLabelText('Note (required)'), '  The camera was run over  ')
    expect(close).toBeEnabled()
    await userEvent.click(close)

    await waitFor(() => expect(onDone).toHaveBeenCalled())
    expect(mockedApi.closeWithoutImages).toHaveBeenCalledWith('DONA', visit, 'other', '  The camera was run over  ')
  })

  it('tells the error when it can not be closed, and stays open to try again', async () => {
    mockedApi.closeWithoutImages.mockRejectedValue(new Error('The images of R0041-DONA_0043 are imported: it can\'t be closed with no images.'))
    const onDone = vi.fn()
    render(<CloseWithoutImagesDialog researchProjectId="DONA" visit={visit} deployment="R0041-DONA_0043" onDone={onDone} onCancel={vi.fn()} />)
    await userEvent.selectOptions(screen.getByLabelText('Why are there no images?'), 'lost')
    await userEvent.click(screen.getByRole('button', { name: 'Close with no images' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('are imported')
    expect(onDone).not.toHaveBeenCalled()
    expect(screen.getByRole('button', { name: 'Close with no images' })).toBeEnabled()
  })

  it('opens it again with no reason, saying what it was closed with', async () => {
    mockedApi.closeWithoutImages.mockResolvedValue(visit)
    const onDone = vi.fn()
    render(<CloseWithoutImagesDialog researchProjectId="DONA" visit={visit} deployment="R0041-DONA_0043" reopen current={{ reason: 'card_failed', note: 'Filled in two days' }} onDone={onDone} onCancel={vi.fn()} />)
    expect(screen.getByRole('dialog', { name: 'Open R0041-DONA_0043 again' })).toHaveTextContent('sd card failed: Filled in two days')
    expect(screen.queryByLabelText('Why are there no images?')).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Open it again' }))

    await waitFor(() => expect(onDone).toHaveBeenCalled())
    expect(mockedApi.closeWithoutImages).toHaveBeenCalledWith('DONA', visit, null, '')
  })

  it('is cancelled with the button or the Escape key', async () => {
    const onCancel = vi.fn()
    render(<CloseWithoutImagesDialog researchProjectId="DONA" visit={visit} deployment="R0041-DONA_0043" onDone={vi.fn()} onCancel={onCancel} />)
    await userEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    await userEvent.keyboard('{Escape}')
    expect(onCancel).toHaveBeenCalledTimes(2)
  })
})
