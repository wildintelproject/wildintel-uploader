import { describe, expect, it } from 'vitest'
import { asksCaptureMethod, cameraStays, withCaptureMethod } from './captureMethod'
import { mergedDetails } from './pages/ImportDeploymentPage'
import { visitFrom } from './pages/VisitsPage'
import { EMPTY_DEPLOYMENT_FIELDS, type StoredVisit } from './types'

describe('capture method (#310)', () => {
  it('is asked only in a research project that uses both', () => {
    expect([1, 2, 3].map((sensor_method) => asksCaptureMethod({ sensor_method }))).toEqual([false, false, true])
    expect(asksCaptureMethod(undefined)).toBe(false)
  })

  it('is the only one of the project, whatever the deployment says', () => {
    expect(withCaptureMethod({ ...EMPTY_DEPLOYMENT_FIELDS, capture_method: 'activityDetection' }, { sensor_method: 2 }).capture_method).toBe('timeLapse')
    expect(withCaptureMethod(EMPTY_DEPLOYMENT_FIELDS, { sensor_method: 1 }).capture_method).toBe('activityDetection')
  })

  it('is what the deployment says in a project with both, activity detection when it says nothing', () => {
    expect(withCaptureMethod({ ...EMPTY_DEPLOYMENT_FIELDS, capture_method: 'timeLapse' }, { sensor_method: 3 }).capture_method).toBe('timeLapse')
    expect(withCaptureMethod(EMPTY_DEPLOYMENT_FIELDS, { sensor_method: 3 }).capture_method).toBe('activityDetection')
  })
})

describe('a new visit of a location (#310)', () => {
  it('does not copy the capture method of the one before', () => {
    const previous = { capture_method: 'timeLapse', camera_height: 1 } as unknown as StoredVisit
    const now = visitFrom(previous, { details: EMPTY_DEPLOYMENT_FIELDS } as never)
    expect(now.details.camera_height).toBe(1)
    expect(now.details.capture_method).toBeNull()
  })

  it('keeps the one chosen in the visit being entered', () => {
    const previous = { capture_method: 'activityDetection' } as unknown as StoredVisit
    const now = visitFrom(previous, { details: { ...EMPTY_DEPLOYMENT_FIELDS, capture_method: 'timeLapse' } } as never)
    expect(now.details.capture_method).toBe('timeLapse')
  })
})

describe('a visit that leaves no camera', () => {
  it('has no capture method', () => {
    expect(cameraStays(['Installation', 'Stolen'])).toBe(true)
    expect(cameraStays(['Revision'])).toBe(true)
    expect(cameraStays(['Desinstallation'])).toBe(false)
    expect(cameraStays(['Revision', 'Stolen'])).toBe(false)
    expect(cameraStays([])).toBe(false)
  })
})

describe('the details of a deployment merged from its sources', () => {
  it('keeps the method chosen when no source says one', () => {
    const chosen = { ...EMPTY_DEPLOYMENT_FIELDS, capture_method: 'timeLapse' as const }
    expect(mergedDetails(chosen, { ...EMPTY_DEPLOYMENT_FIELDS }, null).capture_method).toBe('timeLapse')
  })
})
