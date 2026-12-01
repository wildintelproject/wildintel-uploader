import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, api } from './api'

const PROBLEM = {
  type: 'https://wildintelproject.github.io/wildintel-uploader/latest/errors/#unknown-project', title: 'No such research project',
  status: 404, detail: "There's no research project NOPE.", instance: '/api/sessions',
}

describe('the errors of the API as problem details (#273)', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('fail with the detail of the problem, and keep the problem, its status and its kind', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(PROBLEM), { status: 404, headers: { 'Content-Type': 'application/problem+json' } })))
    const failed = await api.listSessions().catch((e: unknown) => e)
    expect(failed).toBeInstanceOf(ApiError)
    const error = failed as ApiError
    expect(error.message).toBe("There's no research project NOPE.")
    expect([error.status, error.kind, error.problem?.title]).toEqual([404, 'unknown-project', 'No such research project'])
  })

  it('keep the members of their own, such as the field a record refuses', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({ type: 'about:blank', title: 'Unprocessable Content', status: 422, detail: 'Too short.', field: 'acronym' }), { status: 422 })))
    const error = await api.listSessions().catch((e: unknown) => e) as ApiError
    expect([error.message, error.kind, error.problem?.field]).toEqual(['Too short.', undefined, 'acronym'])   // about:blank: no kind of its own
  })

  it('say the text of an answer that is not JSON, as before', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response('Backend not available', { status: 503 })))
    const error = await api.listSessions().catch((e: unknown) => e) as ApiError
    expect([error.message, error.status, error.problem]).toEqual(['Backend not available', 503, undefined])
  })

  it('fail a stream that ends with an error with its problem', async () => {
    const lines = [{ type: 'progress', step: 'cameras', done: 1, total: 2 }, { type: 'error', detail: 'Not a folder.', problem: { type: 'https://x/errors/#images-not-checked', title: "The images can't be checked", detail: 'Not a folder.' } }]
    vi.stubGlobal('fetch', vi.fn(async () => new Response(lines.map((l) => JSON.stringify(l)).join('\n') + '\n', { status: 200 })))
    const error = await api.validateImages('/x', undefined, null, null, () => {}).catch((e: unknown) => e) as ApiError
    expect([error.message, error.kind, error.status]).toEqual(['Not a folder.', 'images-not-checked', undefined])
  })
})
