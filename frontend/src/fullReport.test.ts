import { describe, expect, it } from 'vitest'
import type { Report } from './types'
import { fullReportCsv } from './fullReport'

const report = (entries: Report['entries']) => ({ entries } as unknown as Report)

describe('fullReportCsv', () => {
  it('puts the rows of every folder in one CSV, each saying its folder, and quotes what needs it', () => {
    const csv = fullReportCsv([
      { name: 'DONA_01', report: report([{ identifier: 'IMG_1.JPG', check: 'camera', status: 'failed', message: '0 camera(s): none, 12 without "info"' }]) },
      { name: 'DONA_02', report: report([{ identifier: 'IMG_2.JPG', check: 'exif', status: 'ok', message: 'Fine' }]) },
    ], 'folder')
    expect(csv.split('\r\n')).toEqual([
      'folder,identifier,check,status,message',
      'DONA_01,IMG_1.JPG,camera,failed,"0 camera(s): none, 12 without ""info"""',
      'DONA_02,IMG_2.JPG,exif,ok,Fine',
      '',
    ])
  })
})
