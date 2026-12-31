import type { ImportEvent } from './types'

/** The events of a run with one more: of the progress only the last is kept — the list of thousands of images, copied with each one, froze the page. */
export const withEvent = (events: ImportEvent[], event: ImportEvent): ImportEvent[] =>
  (event.type === 'copy' || event.type === 'metadata') && events[events.length - 1]?.type === event.type ? [...events.slice(0, -1), event] : [...events, event]
