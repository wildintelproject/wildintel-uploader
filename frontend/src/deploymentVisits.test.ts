import { describe, expect, it } from 'vitest'
import { deploymentVisits } from './deploymentVisits'

const visit = (session: string, date: string) => ({ session, date, time: '10:00:00', location_id: 'DONA_01' })

describe('deploymentVisits', () => {
  it('tells apart the installation and the definitive removal of one revision (#361)', () => {
    const put = visit('R0001', '2025-12-01')
    const gone = visit('R0001', '2026-02-12')
    expect(deploymentVisits([gone, put], 'dona_01', 'R0001', 'R0001')).toEqual({ visit: put, end: gone })
  })

  it('takes the visit of each revision, and none for a camera still out', () => {
    const put = visit('R0001', '2025-12-01')
    const seen = visit('R0002', '2026-03-01')
    expect(deploymentVisits([put, seen], 'DONA_01', 'R0001', 'R0002')).toEqual({ visit: put, end: seen })
    expect(deploymentVisits([put], 'DONA_01', 'R0001', null)).toEqual({ visit: put, end: null })
    expect(deploymentVisits([put], 'DONA_01', 'R0003', null)).toBeNull()
  })
})
