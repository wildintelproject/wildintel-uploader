import { describe, expect, it } from 'vitest'
import { NO_IMAGES_REASONS, noImagesLabel, noImagesText } from './noImages'

describe('the reasons a deployment has no images (#287)', () => {
  it('are the four the person can choose, and a stolen camera is told too', () => {
    expect(NO_IMAGES_REASONS.map((r) => r.value)).toEqual(['lost', 'card_failed', 'camera_broken', 'other'])
    expect(NO_IMAGES_REASONS.map((r) => noImagesLabel(r.value))).toEqual(['Images lost or deleted', 'SD card failed', 'Camera broken', 'Other reason'])
    expect(noImagesLabel('stolen')).toBe('Camera stolen')
  })

  it('say the note after the reason, when there is one', () => {
    expect(noImagesText('card_failed')).toBe('SD card failed')
    expect(noImagesText('card_failed', 'Filled in two days')).toBe('SD card failed — Filled in two days')
    expect(noImagesText('camera_broken', null)).toBe('Camera broken')
  })
})
