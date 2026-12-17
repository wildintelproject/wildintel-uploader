import { useId } from 'react'
import { MONTHS } from '../dateFormat'

export interface ClockParts { day: string; month: string; year: string; time: string }
export const NO_CLOCK: ClockParts = { day: '', month: '', year: '', time: '' }

/** "2025-02-12T08:29:24" from what was entered — '' while it is not complete, or is no date and time that exists. */
export function clockTime({ day, month, year, time }: ClockParts): string {
  const at = /^([01]?\d|2[0-3]):([0-5]\d)(?::([0-5]\d))?$/.exec(time.trim())
  if (!at || !(Number(month) >= 1 && Number(month) <= 12) || !/^[1-9]\d{3}$/.test(year) || !/^\d{1,2}$/.test(day)) return ''
  const date = new Date(Date.UTC(Number(year), Number(month) - 1, Number(day)))
  if (date.getUTCDate() !== Number(day)) return ''   // 31 February
  return `${date.toISOString().slice(0, 10)}T${at[1].padStart(2, '0')}:${at[2]}:${at[3] ?? '00'}`
}

/** A date and a time of a camera's clock, written as the application writes them — day, month by name, year and 24-hour time — whatever the language of the browser,
 * which decides how its own date picker shows them. */
export default function ClockTimeInput({ label, value, onChange, inputClass, hintClass }: { label: string; value: ClockParts; onChange: (value: ClockParts) => void; inputClass: string; hintClass: string }) {
  const said = useId()
  const set = (part: keyof ClockParts, v: string) => onChange({ ...value, [part]: v })
  const wrong = Boolean(value.day && value.month && value.year.length >= 3 && value.time.trim().length >= 4) && !clockTime(value)
  return (
    <fieldset>
      <legend className="mb-1 block text-sm font-medium text-zinc-700 dark:text-zinc-300">{label}</legend>
      <div className="flex flex-wrap gap-2">
        <input aria-label="Day" aria-describedby={said} aria-invalid={wrong || undefined} inputMode="numeric" maxLength={2} placeholder="Day" className={`${inputClass} !w-20`} value={value.day} onChange={(e) => set('day', e.target.value)} />
        <select aria-label="Month" aria-describedby={said} aria-invalid={wrong || undefined} className={`${inputClass} !w-28`} value={value.month} onChange={(e) => set('month', e.target.value)}>
          <option value="">Month</option>
          {MONTHS.map((m, i) => <option key={m} value={String(i + 1)}>{m}</option>)}
        </select>
        <input aria-label="Year" aria-describedby={said} aria-invalid={wrong || undefined} inputMode="numeric" maxLength={4} placeholder="Year" className={`${inputClass} !w-24`} value={value.year} onChange={(e) => set('year', e.target.value)} />
        <input aria-label="Time" aria-describedby={said} aria-invalid={wrong || undefined} placeholder="hh:mm:ss" maxLength={8} className={`${inputClass} !w-32 font-mono`} value={value.time} onChange={(e) => set('time', e.target.value)} />
      </div>
      {/* the alert is always there: what appears in it is then announced */}
      <div id={said}>
        <p role="alert" className="mt-1 text-xs text-red-600 dark:text-red-400">{wrong ? 'That date or time does not exist: check the day of that month, the year (4 digits) and the time (00:00 to 23:59).' : ''}</p>
        {!wrong && <p className={hintClass}>24-hour time; the seconds can be left out.</p>}
      </div>
    </fieldset>
  )
}
