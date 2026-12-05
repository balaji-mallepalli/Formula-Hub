import { CURRENT_YEAR } from '../utils/time'

const YEARS = Array.from({ length: 8 }, (_, i) => CURRENT_YEAR - i)

export default function SeasonSelect({ value, onChange }) {
  return (
    <select
      value={value}
      onChange={(e) => onChange(Number(e.target.value))}
      className="rounded border border-f1-line bg-f1-panel px-3 py-2 font-semibold"
    >
      {YEARS.map((y) => (
        <option key={y} value={y}>
          {y}
        </option>
      ))}
    </select>
  )
}
