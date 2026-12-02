import { afterEach, describe, expect, it, vi } from 'vitest'
import { api } from './api'

describe('api.importVisitsCsv', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('sends every option of the import: what to create, the defaults, closing the revision, the coordinates of the location and the images not counted', async () => {
    const fetchMock = vi.fn(async () => new Response(JSON.stringify({ visits: [], problems: [] }), { status: 200, headers: { 'Content-Type': 'application/json' } }))
    vi.stubGlobal('fetch', fetchMock)
    await api.importVisitsCsv('EXAM', 'a,b', false, 'epicollect-csv', undefined, {
      create: { locations: true, cameras: true, sd_cards: true, trappers: true }, defaults: { timezone: 'UTC' }, close_revisions: true, coordinates_from_location: false, photos_not_counted: true,
    })
    const body = JSON.parse((fetchMock.mock.calls[0] as unknown as [string, RequestInit])[1].body as string)
    expect(body).toMatchObject({ close_revisions: true, coordinates_from_location: false, photos_not_counted: true, defaults: { timezone: 'UTC' } })
  })

  it('leaves out the options that are not given', async () => {
    const fetchMock = vi.fn(async () => new Response(JSON.stringify({ visits: [], problems: [] }), { status: 200, headers: { 'Content-Type': 'application/json' } }))
    vi.stubGlobal('fetch', fetchMock)
    await api.importVisitsCsv('EXAM', 'a,b')
    const body = JSON.parse((fetchMock.mock.calls[0] as unknown as [string, RequestInit])[1].body as string)
    expect(body).not.toHaveProperty('photos_not_counted')
    expect(body).not.toHaveProperty('coordinates_from_location')
  })

  it('tells how far the check is, from the stream, and answers what the check says', async () => {
    const events = [{ type: 'progress', step: 'rows', done: 1, total: 2 }, { type: 'progress', step: 'visits', done: 2, total: 2 }, { type: 'done', result: { visits: [], problems: [] } }]
    const fetchMock = vi.fn(async () => new Response(events.map((e) => JSON.stringify(e)).join('\n') + '\n', { status: 200 }))
    vi.stubGlobal('fetch', fetchMock)
    const told: string[] = []
    const result = await api.importVisitsCsv('EXAM', 'a,b', false, 'mapped', undefined, undefined, (p) => told.push(`${p.step} ${p.done}/${p.total}`))
    expect((fetchMock.mock.calls[0] as unknown as [string])[0]).toBe('/api/visits/import-csv/stream')
    expect(told).toEqual(['rows 1/2', 'visits 2/2'])
    expect(result).toEqual({ visits: [], problems: [] })
  })

  it('fails with the error the stream ends with', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({ type: 'error', detail: 'The file has 1 row(s) that cannot be added' }) + '\n', { status: 200 })))
    await expect(api.importVisitsCsv('EXAM', 'a,b', true, 'mapped', undefined, undefined, () => {})).rejects.toThrow('cannot be added')
  })
})
