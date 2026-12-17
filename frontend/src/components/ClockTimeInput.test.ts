import { describe, expect, it } from 'vitest'
import { clockTime } from './ClockTimeInput'

describe('clockTime', () => {
  it('makes a time of the camera clock from day, month, year and 24-hour time, and nothing from what does not exist', () => {
    expect(clockTime({ day: '2', month: '12', year: '2025', time: '8:29' })).toBe('2025-12-02T08:29:00')
    expect(clockTime({ day: '12', month: '2', year: '2025', time: '23:59:59' })).toBe('2025-02-12T23:59:59')
    expect(clockTime({ day: '31', month: '2', year: '2025', time: '08:00' })).toBe('')
    expect(clockTime({ day: '1', month: '1', year: '2025', time: '24:00' })).toBe('')
    expect(clockTime({ day: '1', month: '', year: '2025', time: '08:00' })).toBe('')
    expect(clockTime({ day: '1', month: '13', year: '2025', time: '08:00' })).toBe('')
    expect(clockTime({ day: '12', month: '2', year: '0025', time: '08:29' })).toBe('')
  })
})
