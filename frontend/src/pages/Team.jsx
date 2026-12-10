import { Link, useParams, useSearchParams } from 'react-router-dom'
import { getStandingsProgress, getTeam, getTeamSeason } from '../api'
import ChampionshipChart from '../components/ChampionshipChart'
import SeasonSelect from '../components/SeasonSelect'
import StatList from '../components/StatList'
import Status from '../components/Status'
import { finishLabel, formatPoints, isClassified, ordinal } from '../utils/results'
import { teamColor } from '../utils/teams'
import DriverPhoto from '../components/DriverPhoto'
import TeamLogo from '../components/TeamLogo'
import { CURRENT_YEAR } from '../utils/time'
import { useKeyedFetch } from '../utils/useKeyedFetch'

export default function Team() {
  const { id } = useParams()
  const [search, setSearch] = useSearchParams()
  const profile = useKeyedFetch(id, () => getTeam(id))
  const seasons = profile.data?.seasons

  // ?season= in the URL, else this year, or the team's last season if it isn't racing this year
  const year =
    Number(search.get('season')) ||
    (seasons?.length && !seasons.includes(CURRENT_YEAR) ? seasons[seasons.length - 1] : CURRENT_YEAR)
  const season = useKeyedFetch(`${id}/${year}`, () => getTeamSeason(id, year))
  const progress = useKeyedFetch(year, () => getStandingsProgress(year))

  if (!profile.data) return <Status loading={profile.loading} error={profile.error} />
  const { team, history } = profile.data
  const color = teamColor(team.id)

  return (
    <div>
      <header className="flex items-center gap-5">
        <TeamLogo id={team.id} name={team.name} height={48} />
        <div className="min-w-0 py-1">
          <h1 className="text-3xl leading-tight font-black uppercase italic sm:text-4xl">{team.name}</h1>
          {team.nationality && <p className="mt-1 text-sm text-gray-400">{team.nationality}</p>}
        </div>
      </header>

      <section className="mt-8 rounded-lg border border-f1-line bg-f1-panel p-5">
        <h2 className="mb-5 font-semibold">History</h2>
        <StatList
          stats={[
            { label: history.titles?.length === 1 ? 'Title' : 'Titles', value: history.titles?.length },
            { label: 'Seasons', value: seasons?.length },
            { label: 'Wins', value: history.wins },
            { label: 'Poles', value: history.poles },
            { label: 'Drivers', value: history.drivers },
          ]}
        />
        {history.titles?.length > 0 && (
          <p className="mt-6 text-sm text-gray-400">
            Constructors&apos; champion in <span className="text-white">{history.titles.join(', ')}</span>
          </p>
        )}
        <p className={`${history.titles?.length ? 'mt-2' : 'mt-6'} text-xs text-gray-500`}>
          Poles count races started from P1 on the grid. The constructors&apos; title began in 1958.
        </p>
      </section>

      <div className="mt-10 mb-4 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-2xl font-black uppercase italic">{year} season</h2>
        {seasons?.length > 1 && (
          <SeasonSelect
            value={year}
            years={[...seasons].reverse()}
            onChange={(y) => setSearch({ season: y }, { replace: true })}
          />
        )}
      </div>

      {!season.data ? (
        <Status loading={season.loading} error={season.error} />
      ) : (
        <SeasonView teamId={team.id} season={season.data} color={color} progress={progress.data} progressError={progress.error} />
      )}
    </div>
  )
}

function SeasonView({ teamId, season, color, progress, progressError }) {
  const { standing, drivers, races } = season
  const podiums = races.reduce((n, r) => n + r.cars.filter((c) => ['1', '2', '3'].includes(c.finish)).length, 0)
  // The chart: the team's drivers
  const ids = new Set(drivers.map((d) => d.driver.id))
  const chart = progress && { ...progress, drivers: progress.drivers.filter((e) => ids.has(e.driver.id)) }

  return (
    <>
      <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="space-y-4">
          <section className="rounded-lg border border-f1-line bg-f1-panel p-5">
            <StatList
              stats={[
                { label: 'Championship', value: standing ? ordinal(standing.position) : null },
                { label: 'Points', value: standing ? formatPoints(standing.points) : null },
                { label: 'Wins', value: standing?.wins },
                { label: 'Podiums', value: podiums },
              ]}
            />
          </section>
          {chart?.rounds.length > 0 && chart.drivers.length > 0 ? (
            <ChampionshipChart key={season.season} data={chart} kind="drivers" />
          ) : (
            !progress && (
              <p className="rounded-lg border border-f1-line bg-f1-panel px-4 py-3 text-sm text-gray-400">
                {progressError ? 'The points chart could not be loaded.' : 'Loading the points chart…'}
              </p>
            )
          )}
        </div>
        <section className="self-start rounded-lg border border-f1-line bg-f1-panel">
          <h3 className="border-b border-f1-line px-4 py-3 font-semibold">Drivers</h3>
          <ul className="divide-y divide-f1-line">
            {drivers.map((d) => (
              <li key={d.driver.id}>
                <Link
                  to={`/drivers/${d.driver.id}?season=${season.season}`}
                  className="flex items-center gap-3 px-4 py-3 transition-colors hover:bg-white/5"
                >
                  <span className="w-7 text-right font-black italic tabular-nums" style={{ color }}>
                    {d.driver.number}
                  </span>
                  <DriverPhoto code={d.driver.code} name={d.driver.name} teamId={teamId} season={season.season} size={36} />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate font-semibold">{d.driver.name}</span>
                    <span className="text-xs text-gray-400">
                      {d.weekends} {d.weekends === 1 ? 'weekend' : 'weekends'}
                    </span>
                  </span>
                  <span className="font-semibold tabular-nums">{formatPoints(d.points)}</span>
                </Link>
              </li>
            ))}
          </ul>
          <p className="border-t border-f1-line px-4 py-2 text-xs text-gray-500">Points scored for this team</p>
        </section>
      </div>

      <h3 className="mt-8 mb-3 font-semibold">Race by race</h3>
      <div className="overflow-x-auto rounded-lg border border-f1-line bg-f1-panel">
        <table className="w-full text-left">
          <thead className="border-b border-f1-line text-xs font-medium text-gray-400">
            <tr>
              <th className="w-12 px-4 py-3">Rd</th>
              <th className="px-4 py-3">Grand Prix</th>
              <th className="px-4 py-3">Finishes</th>
              <th className="px-4 py-3 text-right">Pts</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-f1-line">
            {races.map((r) => (
              <tr key={r.round} className="hover:bg-white/5">
                <td className="px-4 py-3 tabular-nums text-gray-400">{r.round}</td>
                <td className="px-4 py-3">
                  <Link to={`/results/${season.season}/${r.round}`} className="font-semibold hover:underline">
                    {r.name.replace(/ Grand Prix$/, '')}
                  </Link>
                </td>
                <td className="px-4 py-3">
                  <div className="flex flex-wrap gap-x-5 gap-y-1">
                    {r.cars.map((c) => (
                      <Link
                        key={c.driver.id}
                        to={`/drivers/${c.driver.id}?season=${season.season}`}
                        className="whitespace-nowrap hover:text-white"
                        title={isClassified(c.finish) ? undefined : (c.status ?? undefined)}
                      >
                        <span className="mr-1.5 text-gray-400">{c.driver.code}</span>
                        <span className={`tabular-nums ${isClassified(c.finish) ? '' : 'text-gray-500'}`}>
                          {finishLabel(c.finish)}
                        </span>
                      </Link>
                    ))}
                  </div>
                </td>
                <td className="px-4 py-3 text-right font-semibold tabular-nums">
                  {r.points ? formatPoints(r.points) : ''}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="border-t border-f1-line px-4 py-2 text-xs text-gray-500">
          Finishes in race order. Points include sprints.
        </p>
      </div>
    </>
  )
}
