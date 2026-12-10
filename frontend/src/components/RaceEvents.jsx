import {
  Ban,
  Check,
  CircleCheck,
  CircleOff,
  CircleX,
  Eye,
  Flag,
  FlagTriangleRight,
  Gavel,
  Play,
  Search,
  TriangleAlert,
  Wrench,
} from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { driverPath } from '../utils/links'
import { FILTERS, byLap, filterEvents, tone, withoutLeadingCode } from '../utils/raceEvents'
import { teamColor } from '../utils/teams'

const ICONS = {
  start: Flag,
  chequered: Flag,
  red_flag: Flag,
  restart: Play,
  sc: TriangleAlert,
  sc_end: TriangleAlert,
  vsc: TriangleAlert,
  vsc_end: TriangleAlert,
  noted: Eye,
  investigation: Search,
  after_race: Search,
  no_action: CircleCheck,
  penalty: Gavel,
  reprimand: Gavel,
  disqualified: Gavel,
  penalty_served: Check,
  black_and_white: FlagTriangleRight,
  deleted: Ban,
  pit: Wrench,
  retired: CircleX,
  did_not_start: CircleOff,
}

const TONE_CLASS = { yellow: 'text-yellow-300', red: 'text-red-400', neutral: 'text-gray-400' }

export function EventIcon({ kind }) {
  const Icon = ICONS[kind] ?? Flag
  return <Icon size={16} strokeWidth={1.75} aria-hidden="true" className={`shrink-0 ${TONE_CLASS[tone(kind)]}`} />
}

/** The cars an event names: team-colour bar and code, linking to the driver's page. */
export function CarChips({ cars, drivers, year }) {
  return cars.map((number) => {
    const d = drivers[number]
    if (!d) return null
    return (
      <Link
        key={number}
        to={driverPath(d.id, year)}
        className="inline-flex items-center gap-1.5 font-semibold hover:underline"
        title={d.name}
      >
        <span className="h-3.5 w-1 rounded" style={{ background: teamColor(d.team.id) }} />
        {d.code}
      </Link>
    )
  })
}

/** One event: icon, the cars it names, and what happened. */
export function EventLine({ event, drivers, year }) {
  const codes = event.cars.map((c) => drivers[c]?.code).filter(Boolean)
  return (
    <li className="flex items-start gap-3 py-2">
      <span className="mt-0.5">
        <EventIcon kind={event.kind} />
      </span>
      <p className="min-w-0 text-sm">
        {codes.length > 0 && (
          <span className="mr-2 inline-flex gap-2">
            <CarChips cars={event.cars} drivers={drivers} year={year} />
          </span>
        )}
        <span className={tone(event.kind) === 'neutral' ? 'text-gray-300' : TONE_CLASS[tone(event.kind)]}>
          {withoutLeadingCode(event.text, codes)}
        </span>
      </p>
    </li>
  )
}

/** The Results page's "Race events" tab: the race lap by lap. */
export default function RaceEvents({ data, year }) {
  const [filter, setFilter] = useState('key')
  const [car, setCar] = useState('')
  const shown = filterEvents(data.events, filter, car)
  // Drivers by code, for the select
  const drivers = Object.entries(data.drivers).sort(([, a], [, b]) => a.code.localeCompare(b.code))

  return (
    <div className="rounded-lg border border-f1-line bg-f1-panel p-4 md:p-6">
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <div className="flex max-w-full overflow-x-auto rounded border border-f1-line p-0.5 [scrollbar-width:none]">
          {FILTERS.map((f) => (
            <button
              key={f.id}
              onClick={() => setFilter(f.id)}
              className={`shrink-0 rounded px-3 py-1.5 text-sm font-medium transition-colors ${
                filter === f.id ? 'bg-white/15 text-white' : 'text-gray-400 hover:text-white'
              }`}
            >
              {f.label}
              <span className="ml-1.5 text-xs tabular-nums text-gray-500">
                {filterEvents(data.events, f.id, car).length}
              </span>
            </button>
          ))}
        </div>
        <select
          value={car}
          onChange={(e) => setCar(e.target.value)}
          className="rounded border border-f1-line bg-f1-dark px-3 py-1.5 text-sm"
          aria-label="Driver"
        >
          <option value="">All drivers</option>
          {drivers.map(([number, d]) => (
            <option key={number} value={number}>
              {d.code}, {d.name}
            </option>
          ))}
        </select>
      </div>

      {shown.length === 0 ? (
        <p className="py-10 text-center text-gray-400">Nothing here for this filter.</p>
      ) : (
        <ol className="divide-y divide-f1-line">
          {byLap(shown).map(({ lap, events }) => (
            <li key={lap} className="grid gap-x-6 py-3 sm:grid-cols-[6rem_1fr]">
              <div className="flex items-baseline justify-between gap-3 sm:flex-col sm:justify-start sm:gap-1">
                <span className="font-semibold tabular-nums">Lap {lap}</span>
                <Link
                  to={`/results/${year}/${data.round}?view=replay&lap=${lap}`}
                  className="text-xs text-gray-500 transition-colors hover:text-white"
                >
                  Watch lap {lap}
                </Link>
              </div>
              <ul>
                {events.map((e, i) => (
                  <EventLine key={i} event={e} drivers={data.drivers} year={year} />
                ))}
              </ul>
            </li>
          ))}
        </ol>
      )}

      <p className="mt-4 text-xs text-gray-500">
        From the FIA race control messages and pit data (OpenF1). Penalties decided after the race
        are already in the classification.
      </p>
    </div>
  )
}
