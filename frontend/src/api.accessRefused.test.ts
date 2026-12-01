import { afterEach, describe, expect, it, vi } from 'vitest'
import { ACCESS_REFUSED, api } from './api'

describe('a request the API refuses because the app did not open the page (#193)', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('fails with what the API says, and tells the app', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({ detail: 'This page was not opened by the app.' }), { status: 401 })))
    const told = vi.fn()
    window.addEventListener(ACCESS_REFUSED, told)
    await expect(api.listSessions()).rejects.toThrow('This page was not opened by the app.')
    window.removeEventListener(ACCESS_REFUSED, told)
    expect(told).toHaveBeenCalledTimes(1)
  })

  it('tells nothing for another error', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({ detail: 'No.' }), { status: 400 })))
    const told = vi.fn()
    window.addEventListener(ACCESS_REFUSED, told)
    await expect(api.listSessions()).rejects.toThrow('No.')
    window.removeEventListener(ACCESS_REFUSED, told)
    expect(told).not.toHaveBeenCalled()
  })
})
