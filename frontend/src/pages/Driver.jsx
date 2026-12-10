import { Link, useParams, useSearchParams } from 'react-router-dom'
import { getDriver, getDriverSeason, getStandingsProgress } from '../api'
import ChampionshipChart from '../components/ChampionshipChart'
import HeadToHead from '../components/HeadToHead'
import SeasonSelect from '../components/SeasonSelect'
import StatList from '../components/StatList'
import Status from '../components/Status'
import { ageOn, finishLabel, formatPoints, isClassified, ordinal } from '../utils/results'
import { teamColor } from '../utils/teams'
import DriverPhoto from '../components/DriverPhoto'
import TeamLogo from '../components/TeamLogo'
import { CURRENT_YEAR } from '../utils/time'
import { useKeyedFetch } from '../utils/useKeyedFetch'

export default function Driver() {
  const { id } = useParams()
  const [search, setSearch] = useSearchParams()
  const profile = useKeyedFetch(id, () => getDriver(id))
  const seasons = profile.data?.seasons

  // ?season= in the URL, else this year, or their last season if they didn't race this year
  const year =
    Number(search.get('season')) ||
    (seasons?.length && !seasons.includes(CURRENT_YEAR) ? seasons[seasons.length - 1] : CURRENT_YEAR)
  const season = useKeyedFetch(`${id}/${year}`, () => getDriverSeason(id, year))
  const progress = useKeyedFetch(year, () => getStandingsProgress(year))

  if (!profile.data) return <Status loading={profile.loading} error={profile.error} />
  const { driver, career, teams } = profile.data
  // The team of their last race in the season shown
  const races = season.data?.races
  const team = races?.length ? races[races.length - 1].team : null
  const color = teamColor(team?.id)

  return (
    <div>
      <DriverHeader driver={driver} team={team} color={color} season={year} />

      <section className="mt-8 rounded-lg border border-f1-line bg-f1-panel p-5">
        <h2 className="mb-5 font-semibold">Career</h2>
        <StatList
          stats={[
            { label: career.titles?.length === 1 ? 'Title' : 'Titles', value: career.titles?.length },
            { label: 'Starts', value: career.starts },
            { label: 'Wins', value: career.wins },
            { label: 'Podiums', value: career.podiums },
            { label: 'Poles', value: career.poles },
            { label: 'Fastest laps', value: career.fastest_laps },
          ]}
        />
        {career.titles?.length > 0 && (
          <p className="mt-6 text-sm text-gray-400">
            World champion in <span className="text-white">{career.titles.join(', ')}</span>
          </p>
        )}
        {teams?.length > 0 && (
          <p className={`${career.titles?.length ? 'mt-1' : 'mt-6'} text-sm text-gray-400`}>
            Raced for{' '}
            {teams.map((t, i) => (
              <span key={t.id}>
                {i > 0 && (i === teams.length - 1 ? ' and ' : ', ')}
                <Link to={`/teams/${t.id}`} className="text-white hover:underline">
                  {t.name}
                </Link>
              </span>
            ))}
          </p>
        )}
        <p className="mt-2 text-xs text-gray-500">
          Poles count races started from P1 on the grid.
          {seasons?.[0] < 2004 && ' Fastest laps are recorded from 2004.'}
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
        <SeasonView
          driver={driver}
          season={season.data}
          color={color}
          progress={progress.data}
          progressError={progress.error}
        />
      )}
    </div>
  )
}

function DriverHeader({ driver, team, color, season }) {
  return (
    <header className="flex flex-wrap items-end gap-5">
      <DriverPhoto code={driver.code} name={driver.name} teamId={team?.id} season={season} size={112} />
      {driver.number && (
        <span
          className="text-7xl leading-[0.8] font-black italic tabular-nums sm:text-8xl"
          style={{ color }}
          aria-label={`Car number ${driver.number}`}
        >
          {driver.number}
        </span>
      )}
      <div className="min-w-0">
        <h1 className="text-3xl leading-tight font-black uppercase italic sm:text-4xl">{driver.name}</h1>
        <p className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-gray-400">
          <span className="font-semibold text-white">{driver.code}</span>
          <span>{driver.nationality}</span>
          {driver.date_of_birth && <span>Age {ageOn(driver.date_of_birth)}</span>}
          {team && (
            <Link to={`/teams/${team.id}`} className="flex items-center gap-2 text-white hover:underline">
              <TeamLogo id={team.id} name={team.name} height={16} />
              {team.name}
            </Link>
          )}
        </p>
      </div>
    </header>
  )
}

function SeasonView({ driver, season, color, progress, progressError }) {
  const { standing, races, head_to_head: h2h } = season
  // The chart: this driver and the team-mates they shared a garage with
  const ids = new Set([driver.id, ...h2h.map((h) => h.teammate.id)])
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
                { label: 'Wins', value: standing?.wins ?? races.filter((r) => r.finish === '1').length },
                { label: 'Podiums', value: season.podiums },
              ]}
            />
          </section>
          {chart?.rounds.length > 0 && chart.drivers.length > 0 ? (
            <ChampionshipChart key={`${season.season}-${driver.id}`} data={chart} kind="drivers" />
          ) : (
            !progress && (
              <p className="rounded-lg border border-f1-line bg-f1-panel px-4 py-3 text-sm text-gray-400">
                {progressError ? 'The points chart could not be loaded.' : 'Loading the points chart…'}
              </p>
            )
          )}
        </div>
        <div className="space-y-4">
          {h2h.map((h) => (
            <HeadToHead key={h.teammate.id} driver={driver} h2h={h} color={color} />
          ))}
        </div>
      </div>

      <h3 className="mt-8 mb-3 font-semibold">Race by race</h3>
      <RacesTable year={season.season} races={races} sprints={season.sprints} />
    </>
  )
}

function RacesTable({ year, races, sprints }) {
  return (
    <div className="overflow-x-auto rounded-lg border border-f1-line bg-f1-panel">
      <table className="w-full text-left">
        <thead className="border-b border-f1-line text-xs font-medium text-gray-400">
          <tr>
            <th className="w-12 px-4 py-3">Rd</th>
            <th className="px-4 py-3">Grand Prix</th>
            <th className="hidden px-4 py-3 text-right md:table-cell">Quali</th>
            <th className="hidden px-4 py-3 text-right sm:table-cell">Grid</th>
            <th className="px-4 py-3 text-right">Finish</th>
            {sprints && <th className="hidden px-4 py-3 text-right md:table-cell">Sprint</th>}
            <th className="px-4 py-3 text-right">Pts</th>
            <th className="hidden px-4 py-3 sm:table-cell">Team-mate</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-f1-line">
          {races.map((r) => {
            const mate = r.teammate
            const beat = r.order != null && mate?.order != null && r.order < mate.order
            const points = r.points + (r.sprint?.points ?? 0)
            return (
              <tr key={r.round} className="hover:bg-white/5">
                <td className="px-4 py-3 tabular-nums text-gray-400">{r.round}</td>
                <td className="px-4 py-3">
                  <Link to={`/results/${year}/${r.round}`} className="font-semibold hover:underline">
                    {r.name.replace(/ Grand Prix$/, '')}
                  </Link>
                </td>
                <td className="hidden px-4 py-3 text-right tabular-nums text-gray-300 md:table-cell">
                  {r.qualifying ?? '–'}
                </td>
                <td className="hidden px-4 py-3 text-right tabular-nums text-gray-300 sm:table-cell">
                  {r.grid === 0 ? 'PL' : (r.grid ?? '–')}
                </td>
                <td
                  className={`px-4 py-3 text-right tabular-nums ${
                    isClassified(r.finish) ? (beat ? 'font-semibold' : '') : 'text-gray-500'
                  }`}
                  title={isClassified(r.finish) ? undefined : r.status ?? undefined}
                >
                  {finishLabel(r.finish)}
                </td>
                {sprints && (
                  <td className="hidden px-4 py-3 text-right tabular-nums text-gray-300 md:table-cell">
                    {r.sprint ? finishLabel(r.sprint.finish) : ''}
                  </td>
                )}
                <td
                  className="px-4 py-3 text-right font-semibold tabular-nums"
                  title={r.sprint?.points ? `${formatPoints(r.points)} + ${formatPoints(r.sprint.points)} in the sprint` : undefined}
                >
                  {points ? formatPoints(points) : ''}
                </td>
                <td className="hidden px-4 py-3 text-gray-400 sm:table-cell">
                  {mate ? (
                    <Link to={`/drivers/${mate.driver.id}`} className="hover:text-white">
                      <span className="mr-2">{mate.driver.code}</span>
                      <span className="tabular-nums">{finishLabel(mate.finish)}</span>
                    </Link>
                  ) : (
                    '–'
                  )}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
      <p className="border-t border-f1-line px-4 py-2 text-xs text-gray-500">
        Bold finishes are ahead of the team-mate. Points include sprints.
      </p>
    </div>
  )
}
