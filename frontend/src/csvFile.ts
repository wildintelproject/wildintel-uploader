/** Reading and writing the CSV files of the lists kept in the settings (trappers, SD cards, cameras). */

/** The rows of a CSV text, the first being the header — the delimiter is the one the header has most of: comma, semicolon or tab. Blank rows are left out. */
export function parseCsv(text: string): string[][] {
  return numberedRows(text).map((r) => r.cells)
}

/** The same rows, each with its number in the file, as a spreadsheet shows it: blank rows count, and a cell of several lines is in one row. */
function numberedRows(text: string): { cells: string[]; number: number }[] {
  const source = text.replace(/^﻿/, '')
  const head = source.split(/\r?\n/, 1)[0] ?? ''
  const delimiter = [',', ';', '\t'].reduce((best, d) => (head.split(d).length > head.split(best).length ? d : best), ',')
  const rows: string[][] = []
  let row: string[] = []
  let cell = ''
  let quoted = false
  for (let i = 0; i < source.length; i++) {
    const c = source[i]
    if (quoted) {
      if (c === '"' && source[i + 1] === '"') { cell += '"'; i++ }
      else if (c === '"') quoted = false
      else cell += c
    } else if (c === '"') quoted = true
    else if (c === delimiter) { row.push(cell); cell = '' }
    else if (c === '\n' || c === '\r') {
      if (c === '\r' && source[i + 1] === '\n') i++
      row.push(cell); cell = ''
      rows.push(row); row = []
    } else cell += c
  }
  if (cell || row.length > 0) { row.push(cell); rows.push(row) }
  return rows.map((cells, i) => ({ cells, number: i + 1 })).filter((r) => r.cells.some((c) => c.trim()))
}

/** The rows as CSV text, a cell quoted when it has to be. */
export function toCsv(rows: string[][]): string {
  const cell = (c: string) => (/[",;\n\r\t]/.test(c) ? `"${c.replace(/"/g, '""')}"` : c)
  return rows.map((r) => r.map(cell).join(',')).join('\r\n') + '\r\n'
}

/** Offers the text to be saved as a file with the name given. */
export function download(name: string, text: string): void {
  const url = URL.createObjectURL(new Blob([text], { type: 'text/csv;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = name
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}

const squash = (name: string) => name.toLowerCase().replace(/[^a-z0-9]/g, '')

/** What reading a CSV text as the items of a list gave. */
export interface ItemsRead<T> { items: T[]; problems: string[]; rows: number[] }   // rows: the row of the file each item is of

/** The items of a CSV text: the columns are found by the key or the label of a field (whatever the case, the spaces or the underscores).
 * A blank is none (null), a day must be YYYY-MM-DD, a row that lacks a `strict` field, or has it wrong, is left out and said, a yes/no is read as yes (yes, true, 1) or none, a value a field finds wrong is left blank and said, and a row without the first field — the one that names the item — is left out and said. */
export function readItems<T extends object>(
  text: string, fields: { key: keyof T & string; label: string; kind?: string; strict?: boolean; options?: { value: string; label?: string }[]; validate?: (value: string) => string | null }[], blank: T, noun: string,
): ItemsRead<T> {
  const [first, ...rows] = numberedRows(text)
  const header = first?.cells
  if (!header) return { items: [], problems: ['The file is empty.'], rows: [] }
  const columns = fields.map((f) => header.findIndex((h) => [squash(f.key), squash(f.label)].includes(squash(h))))
  if (columns[0] < 0) {
    const names = [...new Set([fields[0].key, fields[0].label])].map((n) => `“${n}”`).join(' or ')
    // a field datasheet or a file of visits loaded where a list of things is asked for (#311)
    const visits = header.filter((h) => ['date', 'datetime', 'time', 'session', 'revision', 'trappers', 'actions'].includes(squash(h))).length >= 2
    return { items: [], problems: [
      `The file has no column for the ${fields[0].label.toLowerCase()}: it needs one called ${names}. Its columns are: ${header.join(', ')}.`,
      ...(visits ? [`It looks like a file of visits, not a list of ${noun}s: load it in Register the visits, which creates what is missing.`] : []),
    ], rows: [] }
  }
  const items: T[] = []
  const lines: number[] = []   // the row of the file each item is of
  const problems: string[] = []
  rows.forEach(({ cells: row, number }) => {
    const item: Record<string, unknown> = { ...(blank as Record<string, unknown>) }
    let wrongName = false   // the item has a name, and it is not a good one: said already
    fields.forEach((f, j) => {
      const value = columns[j] >= 0 ? (row[columns[j]] ?? '').trim() : ''
      item[f.key] = j === 0 ? value : value || null
      if (f.kind === 'bool') item[f.key] = /^(yes|true|1|y|si|sí)$/i.test(value) ? 'yes' : null
      if (f.kind === 'select') {
        // A blank is what a new item starts with; another value has to be one of the options, by its value or its label. One written exactly is that one;
        // else whatever its case, when only one is like that: two that differ only in case are not guessed between.
        const alike = f.options?.filter((o) => [o.value, o.label].some((x) => x?.toLowerCase() === value.toLowerCase())) ?? []
        const chosen = f.options?.find((o) => o.value === value) ?? f.options?.find((o) => o.label === value) ?? (alike.length === 1 ? alike[0] : undefined)
        item[f.key] = chosen ? chosen.value : (blank as Record<string, unknown>)[f.key] ?? null
        if (f.strict && !chosen && (value || j === 0)) {   // another one is never put in its place
          if (value) problems.push(`Row ${number}: ${f.label.toLowerCase()} “${value}” is none of ${f.options?.map((o) => o.label ?? o.value).join(', ')}; left out.`)
          else problems.push(`Row ${number}: no ${f.label.toLowerCase()}, so it is not a ${noun}; left out.`)
          wrongName = true
        } else if (value && !chosen) problems.push(`Row ${number}: ${f.label.toLowerCase()} “${value}” is none of ${f.options?.map((o) => o.label ?? o.value).join(', ')}; left as ${String(item[f.key])}.`)
      }
      if (j === 0 && f.strict && value && f.validate?.(value)) {   // what names the item has to be right: nothing is made of a row without it
        problems.push(`Row ${number}: ${f.label.toLowerCase()} “${value}” — ${String(f.validate(value)).replace(/\.$/, '').toLowerCase()}; left out.`)
        item[f.key] = ''
        wrongName = true
        return
      }
      const wrong = j > 0 && value ? f.validate?.(value) : null   // a blank is not wrong: it is none (or, in a `strict` field, left out below)
      if (wrong) {
        item[f.key] = null
        problems.push(`Row ${number}: ${f.label.toLowerCase()} “${value}” — ${wrong.replace(/\.$/, '').toLowerCase()}; left blank.`)
      }
      if (f.kind === 'date' && value && !/^\d{4}-\d{2}-\d{2}$/.test(value)) {
        item[f.key] = null
        problems.push(`Row ${number}: “${value}” is not a day (YYYY-MM-DD); left blank.`)
      }
    })
    const lacking = fields.slice(1).find((f) => f.strict && !item[f.key])   // what a `strict` field asks for is asked of a row too
    if (wrongName) return
    if (!item[fields[0].key]) problems.push(`Row ${number}: no ${fields[0].label.toLowerCase()}, so it is not a ${noun}; left out.`)
    else if (lacking) problems.push(`Row ${number}: no ${lacking.label.toLowerCase()}, so it is not a ${noun}; left out.`)
    else { items.push(item as T); lines.push(number) }
  })
  return { items, problems, rows: lines }
}

/** The items as CSV text — a column per field, headed by its key. */
export function itemsToCsv<T extends object>(items: T[], fields: { key: keyof T & string }[]): string {
  return toCsv([fields.map((f) => f.key), ...items.map((it) => fields.map((f) => String((it as Record<string, unknown>)[f.key] ?? '')))])
}
