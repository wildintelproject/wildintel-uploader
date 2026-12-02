import type { NoImages, NoImagesReason } from './types'

/** The reasons the person can close a deployment with no images with (#287). A camera stolen is not one of them: the visit that finds it says so. */
export const NO_IMAGES_REASONS: { value: NoImagesReason; label: string; hint: string }[] = [
  { value: 'lost', label: 'Images lost or deleted', hint: 'The images were deleted or lost after the card was collected.' },
  { value: 'card_failed', label: 'SD card failed', hint: 'The card could not be read, or it failed in the field.' },
  { value: 'camera_broken', label: 'Camera broken', hint: 'The camera was damaged and took only junk, or nothing.' },
  { value: 'other', label: 'Other reason', hint: 'Say which in the note.' },
]

/** What a reason is called, wherever it is told. */
export function noImagesLabel(reason: NoImages): string {
  if (reason === 'stolen') return 'Camera stolen'
  return NO_IMAGES_REASONS.find((r) => r.value === reason)?.label ?? reason
}

/** What it says of a deployment with no images: why, and the note when there is one. */
export function noImagesText(reason: NoImages, note?: string | null): string {
  return `${noImagesLabel(reason)}${note ? ` — ${note}` : ''}`
}
