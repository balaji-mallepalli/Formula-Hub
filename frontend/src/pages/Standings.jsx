import { useEffect, useState } from 'react'
import { getStandings } from '../api'
import SeasonSelect from '../components/SeasonSelect'
import Status from '../components/Status'
import { teamColor } from '../utils/teams'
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

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-black uppercase italic">
            {year} <span className="text-f1-red">Standings</span>
          </h1>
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
                className={`rounded px-4 py-1 text-sm font-semibold uppercase tracking-wider ${
                  kind === t.id ? 'bg-f1-red text-white' : 'text-gray-400 hover:text-white'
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
        <StandingsTable rows={data.standings} kind={kind} />
      )}
    </div>
  )
}

function StandingsTable({ rows, kind }) {
  const leaderPoints = rows[0].points || 1

  return (
    <div className="overflow-x-auto rounded-lg border border-f1-line bg-f1-panel">
      <table className="w-full text-left">
        <thead className="border-b border-f1-line text-xs uppercase tracking-widest text-gray-400">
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
            return (
              <tr key={row.driver?.id ?? row.team.id} className="hover:bg-white/5">
                <td className="px-4 py-3 text-lg font-black">{row.position}</td>
                <td className="px-4 py-3">
                  <div className="flex items-center gap-3">
                    <span className="h-6 w-1 rounded" style={{ background: color }} />
                    {kind === 'drivers' ? (
                      <div>
                        <span className="font-bold">{row.driver.name}</span>
                        <span className="ml-2 text-sm text-gray-400">{row.driver.code}</span>
                      </div>
                    ) : (
                      <span className="font-bold">{row.team.name}</span>
                    )}
                  </div>
                </td>
                {kind === 'drivers' && (
                  <td className="hidden px-4 py-3 text-gray-400 md:table-cell">
                    {row.team?.name}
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
                    <span className="w-12 text-right font-bold tabular-nums">{row.points}</span>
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
