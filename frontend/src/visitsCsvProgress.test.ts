import { describe, expect, it } from 'vitest'
import { describeVisitsCsvProgress, visitsCsvPercent } from './visitsCsvProgress'

describe('the progress of the check of a CSV of visits', () => {
  it('counts the rows as the first half of the check and the visits as the second', () => {
    expect(visitsCsvPercent({ type: 'progress', step: 'rows', done: 0, total: 200 })).toBe(0)
    expect(visitsCsvPercent({ type: 'progress', step: 'rows', done: 100, total: 200 })).toBe(25)
    expect(visitsCsvPercent({ type: 'progress', step: 'visits', done: 0, total: 200 })).toBe(50)
    expect(visitsCsvPercent({ type: 'progress', step: 'visits', done: 200, total: 200 })).toBe(100)
  })

  it('does not divide by the rows of an empty file', () => {
    expect(visitsCsvPercent({ type: 'progress', step: 'rows', done: 0, total: 0 })).toBe(50)
  })

  it('says what it is doing and how far, and says only that it checks before the first news', () => {
    expect(describeVisitsCsvProgress(null)).toBe('Checking the file…')
    expect(describeVisitsCsvProgress({ type: 'progress', step: 'rows', done: 1200, total: 2116 })).toBe('Reading the rows… 1,200 of 2,116')
    expect(describeVisitsCsvProgress({ type: 'progress', step: 'visits', done: 5, total: 2116 })).toBe('Checking the visits… 5 of 2,116')
  })
})
