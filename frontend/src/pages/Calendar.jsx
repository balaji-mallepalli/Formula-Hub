import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { getSeason } from '../api'
import SeasonSelect from '../components/SeasonSelect'
import Status from '../components/Status'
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

  return (
    <div>
      <div className="mb-6 flex items-center justify-between gap-4">
        <h1 className="text-3xl font-black uppercase italic">
          {year} <span className="text-f1-red">Calendar</span>
        </h1>
        <SeasonSelect value={year} onChange={changeYear} />
      </div>

      {!races ? (
        <Status loading={!error} error={error} />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {races.map((race) => {
            const isNext = race.round === nextRound
            const done = isPast(raceStart(race))
            const card = (
              <article
                className={`h-full rounded-lg border bg-f1-panel p-4 transition ${
                  isNext
                    ? 'border-f1-red ring-2 ring-f1-red/40'
                    : 'border-f1-line hover:border-gray-500'
                } ${done ? 'opacity-60 hover:opacity-100' : ''}`}
              >
                <div className="flex items-baseline justify-between">
                  <span className="text-sm font-semibold uppercase tracking-widest text-gray-400">
                    Round {race.round}
                  </span>
                  {isNext && (
                    <span className="rounded bg-f1-red px-2 py-0.5 text-xs font-bold uppercase">
                      Next
                    </span>
                  )}
                  {done && (
                    <span className="text-xs font-semibold uppercase text-gray-400">
                      Results →
                    </span>
                  )}
                </div>
                <h2 className="mt-1 text-lg font-bold leading-tight">{race.name}</h2>
                <p className="text-sm text-gray-400">
                  {race.locality}, {race.country}
                </p>
                <p className="mt-3 font-semibold tabular-nums">{formatDate(raceStart(race))}</p>
              </article>
            )

            // Finished races link to their results page
            return done ? (
              <Link key={race.round} to={`/results/${year}/${race.round}`}>
                {card}
              </Link>
            ) : (
              <div key={race.round}>{card}</div>
            )
          })}
        </div>
      )}
    </div>
  )
}
