import { ChevronRight } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { getSeason } from '../api'
import SeasonSelect from '../components/SeasonSelect'
import Status from '../components/Status'
import { teamColor } from '../utils/teams'
import { CURRENT_YEAR, formatDate, isPast } from '../utils/time'

// The race itself is always the last session of the weekend.
const raceStart = (race) => race.sessions[race.sessions.length - 1].start

export default function Calendar() {
  const [year, setYear] = useState(CURRENT_YEAR)
  const [races, setRaces] = useState(null)
  const [error, setError] = useState(null)

  const changeYear = (y) => {
    setYear(y)
    setRaces(null) // show "Loading…" while the new season loads
    setError(null)
  }

  useEffect(() => {
    getSeason(year).then(setRaces).catch(setError)
  }, [year])

  const nextRound = races?.find((r) => !isPast(raceStart(r)))?.round
  const done = races?.filter((r) => isPast(raceStart(r))).length ?? 0

  return (
    <div>
      <div className="mb-6 flex items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-black uppercase italic">{year} calendar</h1>
          {races && (
            <p className="mt-1 text-sm text-gray-400">
              {done === races.length
                ? `${races.length} races, all finished`
                : `${done} of ${races.length} races finished`}
            </p>
          )}
        </div>
        <SeasonSelect value={year} onChange={changeYear} />
      </div>

      {!races ? (
        <Status loading={!error} error={error} />
      ) : (
        <ol className="divide-y divide-f1-line overflow-hidden rounded-xl border border-f1-line bg-f1-panel">
          {races.map((race) => (
            <RaceRow
              key={race.round}
              race={race}
              year={year}
              isNext={race.round === nextRound}
              finished={isPast(raceStart(race))}
            />
          ))}
        </ol>
      )}
    </div>
  )
}

function RaceRow({ race, year, isNext, finished }) {
  const content = (
    <div className="grid grid-cols-[1.5rem_3.5rem_1fr] items-center gap-x-3 px-4 py-3 md:grid-cols-[2.5rem_5rem_1fr_14rem_1rem] md:gap-x-4">
      <span className="text-sm tabular-nums text-gray-400">{race.round}</span>
      <span className={`tabular-nums ${isNext ? 'font-semibold text-white' : 'text-gray-300'}`}>
        {formatDate(raceStart(race))}
      </span>
      <div className="min-w-0">
        <p className="truncate font-semibold">{race.name}</p>
        <p className="truncate text-sm text-gray-400">
          {race.locality}, {race.country}
        </p>
      </div>
      {/* Winner for finished races; a marker on the next one */}
      <div className="col-span-full mt-2 min-w-0 pl-26 md:col-span-1 md:mt-0 md:pl-0">
        {race.winner ? (
          <span className="flex min-w-0 items-center gap-2 text-sm">
            <span className="h-4 w-1 shrink-0 rounded-sm" style={{ backgroundColor: teamColor(race.winner.team.id) }} />
            <span className="shrink-0 text-gray-400">Won by</span>
            <span className="truncate font-medium">{race.winner.driver.name}</span>
          </span>
        ) : isNext ? (
          <span className="text-sm font-semibold text-f1-red">Next race</span>
        ) : null}
      </div>
      <span className="hidden text-gray-500 md:block">
        {finished && <ChevronRight size={16} strokeWidth={1.75} aria-hidden="true" />}
      </span>
    </div>
  )

  return (
    <li className={isNext ? 'relative bg-white/[0.03]' : ''}>
      {isNext && <span className="absolute inset-y-0 left-0 w-1 bg-f1-red" aria-hidden="true" />}
      {finished ? (
        // Finished races link to their results page
        <Link to={`/results/${year}/${race.round}`} className="block transition-colors hover:bg-white/5">
          {content}
        </Link>
      ) : (
        content
      )}
    </li>
  )
}
