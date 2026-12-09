import { CURRENT_YEAR } from '../utils/time'

const YEARS = Array.from({ length: 8 }, (_, i) => CURRENT_YEAR - i)

/** A season picker: the last 8 seasons, or `years` (newest first) when given. */
export default function SeasonSelect({ value, onChange, years = YEARS }) {
  return (
    <select
      value={value}
      onChange={(e) => onChange(Number(e.target.value))}
      className="rounded border border-f1-line bg-f1-panel px-3 py-2 font-semibold"
    >
      {years.map((y) => (
        <option key={y} value={y}>
          {y}
        </option>
      ))}
    </select>
  )
}
