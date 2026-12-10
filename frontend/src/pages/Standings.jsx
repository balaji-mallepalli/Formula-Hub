import { Star } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { getStandings, getStandingsProgress } from '../api'
import ChampionshipChart from '../components/ChampionshipChart'
import SeasonSelect from '../components/SeasonSelect'
import Status from '../components/Status'
import { useAuth } from '../context/AuthContext'
import { driverPath, teamPath } from '../utils/links'
import { teamColor } from '../utils/teams'
import DriverPhoto from '../components/DriverPhoto'
import TeamLogo from '../components/TeamLogo'
import { CURRENT_YEAR } from '../utils/time'

const TABS = [
  { id: 'drivers', label: 'Drivers' },
  { id: 'constructors', label: 'Constructors' },
]

export default function Standings() {
  const [year, setYear] = useState(CURRENT_YEAR)
  const [kind, setKind] = useState('drivers')
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const { user } = useAuth()
  const favourite = kind === 'drivers' ? user?.favourite_driver : user?.favourite_team

  // Clear old data while the new table loads
  const select = (newYear, newKind) => {
    setYear(newYear)
    setKind(newKind)
    setData(null)
    setError(null)
  }

  useEffect(() => {
    getStandings(year, kind).then(setData).catch(setError)
  }, [year, kind])

  // The chart's data covers both tabs, so it only reloads when the season changes.
  // It can take a few seconds the first time; the table shows meanwhile.
  const [progress, setProgress] = useState({ year: null, data: null, error: null })
  useEffect(() => {
    let current = true
    getStandingsProgress(year)
      .then((data) => current && setProgress({ year, data, error: null }))
      .catch((error) => current && setProgress({ year, data: null, error }))
    return () => {
      current = false
    }
  }, [year])
  const chart = progress.year === year ? progress : { data: null, error: null }

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-black uppercase italic">{year} standings</h1>
          {data?.round > 0 && (
            <p className="text-sm text-gray-400">After round {data.round}</p>
          )}
        </div>
        <div className="flex gap-3">
          <div className="flex rounded border border-f1-line bg-f1-panel p-1">
            {TABS.map((t) => (
              <button
                key={t.id}
                onClick={() => select(year, t.id)}
                className={`rounded px-4 py-1 text-sm font-medium transition-colors ${
                  kind === t.id ? 'bg-white/10 text-white' : 'text-gray-400 hover:text-white'
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>
          <SeasonSelect value={year} onChange={(y) => select(y, kind)} />
        </div>
      </div>

      {!data ? (
        <Status loading={!error} error={error} />
      ) : data.standings.length === 0 ? (
        <p className="py-16 text-center text-gray-400">No races completed yet this season.</p>
      ) : (
        <>
          {chart.data ? (
            chart.data.rounds.length > 0 && (
              // Keyed by season and tab, so the selected lines reset when either changes
              <ChampionshipChart key={`${year}-${kind}-${favourite}`} data={chart.data} kind={kind} favourite={favourite} />
            )
          ) : (
            <p className="mb-6 rounded-lg border border-f1-line bg-f1-panel px-4 py-3 text-sm text-gray-400">
              {chart.error ? 'The points chart could not be loaded.' : 'Loading the points chart…'}
            </p>
          )}
          <StandingsTable rows={data.standings} kind={kind} favourite={favourite} year={year} />
        </>
      )}
    </div>
  )
}

function StandingsTable({ rows, kind, favourite, year }) {
  const leaderPoints = rows[0].points || 1

  return (
    <div className="overflow-x-auto rounded-lg border border-f1-line bg-f1-panel">
      <table className="w-full text-left">
        <thead className="border-b border-f1-line text-xs font-medium text-gray-400">
          <tr>
            <th className="w-14 px-4 py-3">Pos</th>
            <th className="px-4 py-3">{kind === 'drivers' ? 'Driver' : 'Team'}</th>
            {kind === 'drivers' && <th className="hidden px-4 py-3 md:table-cell">Team</th>}
            <th className="w-16 px-4 py-3 text-right">Wins</th>
            <th className="w-48 px-4 py-3 text-right">Points</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-f1-line">
          {rows.map((row) => {
            const color = teamColor(row.team?.id)
            const id = row.driver?.id ?? row.team.id
            const mine = id === favourite
            return (
              <tr key={id} className={mine ? 'bg-white/5' : 'hover:bg-white/5'}>
                <td className="px-4 py-3 font-semibold tabular-nums text-gray-300">{row.position}</td>
                <td className="px-4 py-3">
                  <div className="flex items-center gap-3">
                    {kind === 'drivers' ? (
                      <DriverPhoto code={row.driver.code} name={row.driver.name} teamId={row.team?.id} season={year} size={28} />
                    ) : (
                      <span className="flex w-16 shrink-0 justify-center">
                        <TeamLogo id={row.team.id} name={row.team.name} height={20} />
                      </span>
                    )}
                    {kind === 'drivers' ? (
                      <div>
                        <Link to={driverPath(row.driver.id, year)} className="font-semibold hover:underline">
                          {row.driver.name}
                        </Link>
                        <span className="ml-2 text-sm text-gray-400">{row.driver.code}</span>
                      </div>
                    ) : (
                      <Link to={teamPath(row.team.id, year)} className="font-semibold hover:underline">
                        {row.team.name}
                      </Link>
                    )}
                    {mine && (
                      <Star size={14} strokeWidth={1.75} className="shrink-0 text-gray-400" aria-label="Your favourite" />
                    )}
                  </div>
                </td>
                {kind === 'drivers' && (
                  <td className="hidden px-4 py-3 text-gray-400 md:table-cell">
                    {row.team && (
                      <Link to={teamPath(row.team.id, year)} className="hover:text-white">
                        {row.team.name}
                      </Link>
                    )}
                  </td>
                )}
                <td className="px-4 py-3 text-right tabular-nums">{row.wins}</td>
                <td className="px-4 py-3">
                  <div className="flex items-center justify-end gap-3">
                    {/* Bar shows points relative to the leader */}
                    <div className="hidden h-1.5 w-24 overflow-hidden rounded bg-f1-dark sm:block">
                      <div
                        className="h-full rounded"
                        style={{ width: `${(row.points / leaderPoints) * 100}%`, background: color }}
                      />
                    </div>
                    <span className="w-12 text-right font-semibold tabular-nums">{row.points}</span>
                  </div>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
