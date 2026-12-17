import { describe, expect, it } from 'vitest'
import { itemsToCsv, parseCsv, readItems, toCsv } from './csvFile'

const FIELDS = [{ key: 'label' as const, label: 'Label' }, { key: 'brand' as const, label: 'Brand' }, { key: 'in_service' as const, label: 'In production since', kind: 'date' }]
const BLANK = { label: 'New', brand: null, in_service: null } as { label: string; brand: string | null; in_service: string | null }

describe('parseCsv and toCsv', () => {
  it('read quotes, doubled quotes, line breaks inside a cell and the delimiter of the header', () => {
    expect(parseCsv('﻿a;b\r\n"x;y";"say ""hi"""\n\n1;2')).toEqual([['a', 'b'], ['x;y', 'say "hi"'], ['1', '2']])
  })

  it('write what they read', () => {
    const rows = [['a', 'b'], ['x,y', 'say "hi"\nnow']]
    expect(parseCsv(toCsv(rows))).toEqual(rows)
  })
})

describe('readItems', () => {
  it('finds the columns by key or label, and takes a blank as none', () => {
    const { items, problems } = readItems('Brand,label,In_Production_Since\nSanDisk,A12,2025-03-01\n,B2,\n', FIELDS, BLANK, 'SD card')

    expect(items).toEqual([{ label: 'A12', brand: 'SanDisk', in_service: '2025-03-01' }, { label: 'B2', brand: null, in_service: null }])
    expect(problems).toEqual([])
  })

  it('leaves out a row with no name, and a day that is not one, and says so', () => {
    const { items, problems } = readItems('label,in_service\n,2025-01-01\nA1,1/3/2025\n', FIELDS, BLANK, 'SD card')

    expect(items).toEqual([{ label: 'A1', brand: null, in_service: null }])
    expect(problems).toEqual(['Row 2: no label, so it is not a SD card; left out.', 'Row 3: “1/3/2025” is not a day (YYYY-MM-DD); left blank.'])
  })

  it('refuses a file without the column that names the item', () => {
    expect(readItems('brand\nSanDisk\n', FIELDS, BLANK, 'SD card').problems[0]).toMatch(/no column for the label/)
    expect(readItems('', FIELDS, BLANK, 'SD card').problems).toEqual(['The file is empty.'])
  })
})

describe('readItems with a field to pick from', () => {
  const PICK = [...FIELDS, { key: 'status' as const, label: 'Status', kind: 'select', options: [{ value: 'active' }, { value: 'stolen' }] }]
  const BLANK_PICK = { ...BLANK, status: 'active' } as typeof BLANK & { status: string | null }

  it('takes one of the options whatever its case, a blank as what a new item has, and says any other', () => {
    const { items, problems } = readItems('label,status\nA1,STOLEN\nA2,\nA3,gone\n', PICK, BLANK_PICK, 'camera')

    expect(items.map((i) => i.status)).toEqual(['stolen', 'active', 'active'])
    expect(problems).toEqual(['Row 4: status “gone” is none of active, stolen; left as active.'])
  })
})

describe('itemsToCsv', () => {
  it('has a column per field, headed by its key', () => {
    expect(itemsToCsv([{ label: 'A12', brand: null, in_service: '2025-03-01' }], FIELDS)).toBe('label,brand,in_service\r\nA12,,2025-03-01\r\n')
  })
})

describe('readItems with fields that are checked or are yes or no', () => {
  const fields = [
    { key: 'id' as const, label: 'Id' },
    { key: 'lat' as const, label: 'Latitude', validate: (v: string) => (v === '' || Math.abs(Number(v)) <= 90 ? null : 'A number from -90 to 90.') },
    { key: 'dst' as const, label: 'Ignores DST', kind: 'bool' },
  ]
  const blank = { id: '', lat: null, dst: null } as { id: string; lat: string | null; dst: string | null }

  it('leaves blank what a field finds wrong, and says so, and reads yes or no', () => {
    const { items, problems } = readItems('id,lat,dst\nA,95,true\nB,12.5,no\n', fields, blank, 'location')

    expect(items).toEqual([{ id: 'A', lat: null, dst: 'yes' }, { id: 'B', lat: '12.5', dst: null }])
    expect(problems).toEqual(['Row 2: latitude “95” — a number from -90 to 90; left blank.'])
  })
})

describe('a file of visits loaded as a list', () => {
  it('names the column it needs, and says where the file goes (#311)', () => {
    const { problems } = readItems('Trappers,Session,Date,Time\nAna,R0001,2026-01-01,10:00\n', [{ key: 'id', label: 'Location id' }], { id: '' }, 'location')
    expect(problems[0]).toContain('it needs one called “id” or “Location id”')
    expect(problems[1]).toContain('It looks like a file of visits')
  })
})

describe('readItems, choices of a list that names an item (#306)', () => {
  const fields = [
    { key: 'trapper' as const, label: 'Trapper', kind: 'select', strict: true, options: [{ value: 'Ana Pérez' }, { value: 'Luis Gómez' }] },
    { key: 'role' as const, label: 'Role', kind: 'select', strict: true, options: [{ value: 'contributor' }, { value: 'principalInvestigator', label: 'Principal investigator' }] },
  ]
  const blank = { trapper: 'Ana Pérez', role: 'contributor' }

  it('matches them whatever their case, never puts another in their place, and keeps the row of the file', () => {
    const read = readItems('trapper,role\nluis gómez,principalInvestigator\nEva,contributor\n,contributor\nAna Pérez,boss\nAna Pérez,\nLuis Gómez,Principal Investigator\n', fields, blank, 'role')

    expect(read.items).toEqual([{ trapper: 'Luis Gómez', role: 'principalInvestigator' }, { trapper: 'Ana Pérez', role: 'contributor' }, { trapper: 'Luis Gómez', role: 'principalInvestigator' }])
    expect(read.rows).toEqual([2, 6, 7])
    expect(read.problems).toHaveLength(3)
    expect(read.problems[0]).toMatch(/^Row 3: trapper “Eva” is none of .*; left out\.$/)
    expect(read.problems[1]).toBe('Row 4: no trapper, so it is not a role; left out.')
    expect(read.problems[2]).toMatch(/^Row 5: role “boss” .*; left out\.$/)
  })

  it('takes the one written exactly of two that differ only in case, and neither of them for a third way of writing it', () => {
    const two = [{ key: 'trapper' as const, label: 'Trapper', kind: 'select', strict: true, options: [{ value: 'Ana' }, { value: 'ana' }] }, fields[1]]

    const read = readItems('trapper,role\nana,contributor\nANA,contributor\n', two, blank, 'role')

    expect(read.items).toEqual([{ trapper: 'ana', role: 'contributor' }])
    expect(read.problems).toHaveLength(1)
  })
})


describe('readItems, the number of a row (#306)', () => {
  it('is the one of the file, blank rows counted', () => {
    const read = readItems('label,brand\n\nA1,"San\nDisk"\n\n,Nobody\nB2,\n', [{ key: 'label' as const, label: 'Label' }, { key: 'brand' as const, label: 'Brand' }], { label: '', brand: null as string | null }, 'SD card')

    expect(read.rows).toEqual([3, 6])
    expect(read.problems).toEqual(['Row 5: no label, so it is not a SD card; left out.'])
  })
})
