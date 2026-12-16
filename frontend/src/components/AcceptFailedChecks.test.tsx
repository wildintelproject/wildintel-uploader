import { describe, expect, it } from 'vitest'
import { isAccepted, withAccepted, withoutAccepted } from './AcceptFailedChecks'
import { fillFromPreviousRevision } from '../pages/ImportDeploymentPage'
import { EMPTY_DEPLOYMENT_FIELDS } from '../types'
import type { Acceptances } from './AcceptFailedChecks'

const FAILURE = { check: 'time_range', label: 'Image dates fit the deployment', message: '1 image(s) outside' }
const ACCEPTED: Acceptances = { '/card/a': { time_range: 'no trapper photo' } }

describe('accepting a failed check (#303)', () => {
  it('stands only for that deployment and that check', () => {
    expect(isAccepted(ACCEPTED, '/card/a', FAILURE)).toBe(true)
    expect(isAccepted(ACCEPTED, '/card/b', FAILURE)).toBe(false)
    expect(isAccepted(ACCEPTED, '/card/a', { ...FAILURE, check: 'camera' })).toBe(false)
  })

  it('writes the reason after what the user wrote, and leaves the rest as they are', () => {
    expect(withAccepted({ comments: 'Fallen tree' }, ACCEPTED, '/card/a', [FAILURE]).comments)
      .toBe('Fallen tree\nAccepted although "Image dates fit the deployment" failed (1 image(s) outside): no trapper photo')
    const untouched = { comments: 'Fallen tree' }
    expect(withAccepted(untouched, ACCEPTED, '/card/b', [FAILURE])).toBe(untouched)
  })

  it('does not carry the note to the next deployment of the location, only what the user wrote', () => {
    const comments = withAccepted({ comments: 'Fallen tree' }, ACCEPTED, '/card/a', [FAILURE]).comments
    expect(withoutAccepted(comments)).toBe('Fallen tree')
    expect(fillFromPreviousRevision(EMPTY_DEPLOYMENT_FIELDS, { ...EMPTY_DEPLOYMENT_FIELDS, comments }).comments).toBe('Fallen tree')
    expect(withoutAccepted('Accepted although "late", the card was fine')).toBe('Accepted although "late", the card was fine')
    expect(withoutAccepted(withAccepted({ comments: null }, ACCEPTED, '/card/a', [FAILURE]).comments)).toBeNull()
  })
})
