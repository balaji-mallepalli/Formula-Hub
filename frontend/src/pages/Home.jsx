import { Timer } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { getHome } from '../api'
import FavouritesCard from '../components/FavouritesCard'
import NextRaceCard from '../components/NextRaceCard'
import Status from '../components/Status'
import { useAuth } from '../context/AuthContext'
import { driverPath, teamPath } from '../utils/links'
import { teamColor } from '../utils/teams'
import DriverPhoto from '../components/DriverPhoto'
import TeamLogo from '../components/TeamLogo'
import { formatDay } from '../utils/time'

export default function Home() {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const { user } = useAuth()

  useEffect(() => {
    getHome().then(setData).catch(setError)
  }, [])

  if (!data) return <Status loading={!error} error={error} />
  const { next_race: next, season, next_season: nextSeason } = data

  return (
    <div className="space-y-8">
      {next ? (
        <NextRaceCard race={next} />
      ) : season ? (
        <SeasonVerdict season={season} nextSeason={nextSeason} />
      ) : (
        <p className="py-16 text-center text-gray-400">No race data yet.</p>
      )}

      {season && (user?.favourite_driver || user?.favourite_team) && (
        <FavouritesCard user={user} year={season.year} lastRace={season.last_race} />
      )}

      {season && (
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="lg:col-span-2">
            <LastRace race={season.last_race} year={season.year} final={season.complete} />
          </div>
          {/* In race weeks the drivers' table sits here; off-season it is in the verdict */}
          {next ? (
            <Championship
              title={season.complete ? `${season.year} final standings` : 'Drivers’ championship'}
              rows={season.drivers}
              kind="drivers"
              year={season.year}
            />
          ) : (
            <Championship
              title="Constructors’ championship"
              rows={season.constructors}
              kind="constructors"
              year={season.year}
            />
          )}
        </div>
      )}
    </div>
  )
}

// Between seasons: say who won, in words, next to the final top 5
function SeasonVerdict({ season, nextSeason }) {
  const [champion, runnerUp] = season.drivers
  const teamChampion = season.constructors[0]
  const margin = champion.points - runnerUp.points
  const finished = season.complete

  return (
    <section className="grid items-center gap-8 lg:grid-cols-5">
      <div className="lg:col-span-3">
        <p className="text-gray-400">
          {finished ? `${season.year} season, final result` : `${season.year} season, after round ${season.round}`}
        </p>
        <h1 className="mt-2 flex items-center gap-5 text-4xl leading-tight font-black uppercase italic md:text-6xl">
          <DriverPhoto code={champion.driver.code} name={champion.driver.name} teamId={champion.team?.id} season={season.year} size={88} />
          <Link to={driverPath(champion.driver.id, season.year)} className="hover:underline">
            {champion.driver.name}
          </Link>
        </h1>
        <p className="mt-4 max-w-xl text-lg leading-relaxed text-gray-300">
          {finished ? `is the ${season.year} world champion` : 'leads the championship'}, with{' '}
          {champion.points} points and {champion.wins} wins for {champion.team?.name}, {margin} points clear of{' '}
          {runnerUp.driver.name}. {teamChampion.team.name}{' '}
          {finished ? 'won' : 'lead'} the constructors’ championship with {teamChampion.points} points.
        </p>
        <div className="mt-6 flex flex-wrap items-center gap-x-6 gap-y-3">
          <Link
            to="/standings"
            className="rounded-lg bg-f1-red px-5 py-2.5 font-semibold transition-colors hover:bg-red-700"
          >
            See the final standings
          </Link>
          <Link
            to={`/results/${season.year}/${season.last_race.round}?view=replay`}
            className="font-semibold text-gray-300 transition-colors hover:text-white"
          >
            Replay the {season.last_race.name}
          </Link>
        </div>
        {nextSeason && (
          <p className="mt-8 text-sm text-gray-400">
            The {nextSeason.year} season starts on {formatDay(nextSeason.start)} with the {nextSeason.name}{' '}
            in {nextSeason.locality}.
          </p>
        )}
      </div>
      <div className="lg:col-span-2">
        <Championship title="Drivers’ championship" rows={season.drivers} kind="drivers" year={season.year} />
      </div>
    </section>
  )
}

function LastRace({ race, year, final }) {
  const base = `/results/${year}/${race.round}`
  const links = [
    ['Full results', base],
    ['Race replay', `${base}?view=replay`],
    ['Tyre strategy', `${base}?view=strategy`],
    ['Head-to-head', `${base}?view=h2h`],
  ]
  return (
    <section className="h-full rounded-xl border border-f1-line bg-f1-panel p-5 md:p-6">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4">
        <h2 className="text-xl font-semibold">{race.name}</h2>
        <p className="text-sm text-gray-400">
          {final ? 'Final race of the season' : `Latest race, round ${race.round}`}, {formatDay(race.date)}
        </p>
      </div>
      <ol className="mt-4 divide-y divide-f1-line">
        {race.podium.map((r) => (
          <li key={r.driver.id} className="flex items-center gap-4 py-3">
            <span className="w-5 text-lg font-semibold tabular-nums text-gray-400">{r.position}</span>
            <DriverPhoto code={r.driver.code} name={r.driver.name} teamId={r.team.id} season={year} size={40} />
            <div className="min-w-0 flex-1">
              <Link to={driverPath(r.driver.id, year)} className="block truncate font-semibold hover:underline">
                {r.driver.name}
              </Link>
              <Link to={teamPath(r.team.id, year)} className="text-sm text-gray-400 hover:text-white">
                {r.team.name}
              </Link>
            </div>
            <span className="tabular-nums text-gray-300">{r.time ?? r.status}</span>
          </li>
        ))}
      </ol>
      {race.fastest_lap && (
        // Purple = fastest, as on the timing screens
        <p className="mt-3 flex items-center gap-2 text-sm text-gray-400">
          <Timer size={16} strokeWidth={1.75} className="text-purple-400" aria-hidden="true" />
          Fastest lap: {race.fastest_lap.driver.name},{' '}
          <span className="tabular-nums text-purple-400">{race.fastest_lap.time}</span>
        </p>
      )}
      <nav className="mt-5 flex flex-wrap gap-2 border-t border-f1-line pt-4" aria-label="More on this race">
        {links.map(([label, to]) => (
          <Link
            key={label}
            to={to}
            className="rounded-lg border border-f1-line px-3 py-1.5 text-sm text-gray-300 transition-colors hover:border-gray-500 hover:text-white"
          >
            {label}
          </Link>
        ))}
      </nav>
    </section>
  )
}

function Championship({ title, rows, kind, year }) {
  const leader = rows[0]?.points || 1
  return (
    <section className="h-full rounded-xl border border-f1-line bg-f1-panel p-5 md:p-6">
      <h2 className="text-xl font-semibold">{title}</h2>
      <ol className="mt-4 space-y-3">
        {rows.map((r) => {
          const color = teamColor(r.team?.id)
          return (
            <li key={r.driver?.id ?? r.team.id}>
              <div className="flex items-center gap-3">
                <span className="w-4 text-sm tabular-nums text-gray-400">{r.position}</span>
                {kind === 'drivers' ? (
                  <DriverPhoto code={r.driver.code} name={r.driver.name} teamId={r.team?.id} season={year} size={24} />
                ) : (
                  <span className="flex w-12 shrink-0 justify-center">
                    <TeamLogo id={r.team.id} name={r.team.name} height={16} />
                  </span>
                )}
                <Link
                  to={kind === 'drivers' ? driverPath(r.driver.id, year) : teamPath(r.team.id, year)}
                  className="min-w-0 flex-1 truncate font-medium hover:underline"
                >
                  {kind === 'drivers' ? r.driver.name : r.team.name}
                </Link>
                <span className="tabular-nums font-semibold">{r.points}</span>
              </div>
              {/* Points relative to the leader */}
              <div className={`mt-1.5 h-1 overflow-hidden rounded-full bg-f1-dark ${kind === 'drivers' ? 'ml-14' : 'ml-[5.5rem]'}`}>
                <div className="h-full rounded-full" style={{ width: `${(r.points / leader) * 100}%`, backgroundColor: color }} />
              </div>
            </li>
          )
        })}
      </ol>
      <Link to="/standings" className="mt-5 inline-block text-sm text-gray-400 transition-colors hover:text-white">
        All standings
      </Link>
    </section>
  )
}
