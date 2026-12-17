import { useEffect, useMemo, useRef, useState } from 'react'
import type { KeyboardEvent, ReactNode } from 'react'

export interface SearchOption {
  value: string
  /** What it is, in bold: "R0002-DONA_01", "SD card 36". */
  title: string
  /** A line under it: "Card collected · 15 Nov 2020", "32 GB · SanDisk Extreme". */
  subtitle?: string
  /** A word at its right: "Suggested", the card of a visit. */
  tag?: string
  /** What else it is found by when typing, besides its title and its line. */
  search?: string
}

/** A select that opens to a list with a box to filter it at its top — each option a title, a line under it and a word at its right —; and,
 * while nothing is picked, the option suggested, to apply with one click. */
export default function SearchSelect({ id, ariaLabel, options, value, onChange, placeholder, filterPlaceholder, suggested, clearLabel, invalid = false, renderPicked }: {
  id: string
  ariaLabel: string
  options: SearchOption[]
  /** The value picked, or '' for none. */
  value: string
  onChange: (value: string) => void
  placeholder: string
  filterPlaceholder: string
  /** The option suggested — said under the select, with a button to apply it, while nothing is picked. */
  suggested?: SearchOption | null
  /** The name of the button that takes the pick back; none: it cannot be taken back. */
  clearLabel?: string
  invalid?: boolean
  /** How the one picked is shown in the box, instead of its title alone. */
  renderPicked?: (option: SearchOption) => ReactNode
}) {
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')
  const [active, setActive] = useState(0)
  const box = useRef<HTMLDivElement>(null)
  const filter = useRef<HTMLInputElement>(null)
  const picked = options.find((o) => o.value === value)

  const shown = useMemo(() => {
    const needle = query.trim().toLowerCase()
    return needle ? options.filter((o) => [o.title, o.subtitle, o.tag, o.search].filter(Boolean).join(' ').toLowerCase().includes(needle)) : options
  }, [options, query])

  useEffect(() => { if (open) { setQuery(''); setActive(0); filter.current?.focus() } }, [open])
  // a click anywhere else closes it
  useEffect(() => {
    if (!open) return
    const away = (e: MouseEvent) => { if (box.current && !box.current.contains(e.target as Node)) setOpen(false) }
    document.addEventListener('mousedown', away)
    return () => document.removeEventListener('mousedown', away)
  }, [open])

  function choose(option: SearchOption) {
    onChange(option.value)
    setOpen(false)
  }

  function keys(e: KeyboardEvent<HTMLInputElement>) {
    if (e.key === 'ArrowDown') { e.preventDefault(); setActive((i) => Math.min(i + 1, shown.length - 1)) }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setActive((i) => Math.max(i - 1, 0)) }
    else if (e.key === 'Enter') { e.preventDefault(); if (shown[active]) choose(shown[active]) }
    else if (e.key === 'Escape') setOpen(false)
  }

  return (
    <div ref={box} className="relative">
      <div className="relative">
        <button id={id} type="button" role="combobox" aria-label={ariaLabel} aria-haspopup="listbox" aria-expanded={open} aria-controls={`${id}-listbox`} aria-invalid={invalid || undefined}
                onClick={() => setOpen((o) => !o)}
                className={`flex w-full items-center justify-between gap-2 rounded-lg border bg-white dark:bg-zinc-900 px-3 py-2.5 text-left text-sm transition-colors
                  ${open ? 'border-blue-500 ring-1 ring-blue-500' : invalid ? 'border-red-500' : 'border-zinc-300 dark:border-zinc-700 hover:border-zinc-400 dark:hover:border-zinc-500'}`}>
          <span className={`truncate ${picked ? 'font-mono font-semibold text-zinc-900 dark:text-zinc-100' : 'text-zinc-400 dark:text-zinc-500'}`}>{picked ? (renderPicked ? renderPicked(picked) : picked.title) : placeholder}</span>
          <span aria-hidden="true" className={`shrink-0 text-xs text-zinc-400 ${picked && clearLabel ? 'mr-5' : ''}`}>▾</span>
        </button>
        {picked && clearLabel && (
          <button type="button" aria-label={clearLabel} onClick={() => onChange('')}
                  className="absolute inset-y-0 right-7 flex items-center text-zinc-400 hover:text-zinc-600 dark:hover:text-zinc-200">
            <svg aria-hidden="true" className="h-3.5 w-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.5}><path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" /></svg>
          </button>
        )}
      </div>
      {!picked && suggested && (
        <p className="mt-1.5 flex items-center gap-2 text-xs text-zinc-500 dark:text-zinc-400">
          Suggested: <span className="font-mono font-semibold text-zinc-700 dark:text-zinc-200">{suggested.title}</span>
          <button type="button" aria-label={`Apply ${suggested.title} to ${ariaLabel}`} onClick={() => onChange(suggested.value)}
                  className="rounded-md border border-blue-400/60 bg-blue-50 dark:bg-blue-500/10 px-2 py-0.5 font-semibold text-blue-700 dark:text-blue-300 hover:bg-blue-100 dark:hover:bg-blue-500/20">Apply</button>
        </p>
      )}
      {open && (
        <div className="absolute z-20 mt-1 w-full min-w-[18rem] overflow-hidden rounded-xl border border-zinc-200 dark:border-zinc-700 bg-white dark:bg-zinc-900 shadow-2xl">
          <div className="border-b border-zinc-200 dark:border-zinc-800 p-2">
            <input ref={filter} type="text" aria-label={`Filter ${ariaLabel}`} placeholder={filterPlaceholder} value={query} autoComplete="off"
                   onChange={(e) => { setQuery(e.target.value); setActive(0) }} onKeyDown={keys}
                   className="w-full rounded-lg border border-zinc-300 dark:border-zinc-700 bg-white dark:bg-zinc-950 px-3 py-2 text-sm text-zinc-900 dark:text-zinc-100 focus:outline-none focus:ring-1 focus:ring-blue-500" />
          </div>
          <ul id={`${id}-listbox`} role="listbox" aria-label={ariaLabel} className="max-h-64 overflow-y-auto py-1">
            {shown.length === 0 && <li className="px-4 py-3 text-sm text-zinc-500 dark:text-zinc-400">No matches</li>}
            {shown.map((o, i) => (
              <li key={o.value} role="option" aria-selected={o.value === value} data-title={o.title}
                  onMouseDown={(e) => { e.preventDefault(); choose(o) }} onMouseEnter={() => setActive(i)}
                  className={`cursor-pointer px-4 py-2.5 ${i === active ? 'bg-zinc-100 dark:bg-zinc-800' : ''} ${o.value === value ? 'border-l-2 border-blue-500' : 'border-l-2 border-transparent'}`}>
                <span className="flex items-center justify-between gap-3">
                  <span className="font-mono text-sm font-semibold text-zinc-900 dark:text-zinc-100">{o.title}</span>
                  {o.tag && (
                    <span className={o.tag === 'Suggested'
                      ? 'rounded-full border border-blue-400/60 bg-blue-50 dark:bg-blue-500/10 px-2 py-0.5 text-[11px] font-semibold text-blue-700 dark:text-blue-300'
                      : 'font-mono text-xs font-semibold text-zinc-500 dark:text-zinc-400'}>{o.tag}</span>
                  )}
                </span>
                {o.subtitle && <span className="block text-xs text-zinc-500 dark:text-zinc-400">{o.subtitle}</span>}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
