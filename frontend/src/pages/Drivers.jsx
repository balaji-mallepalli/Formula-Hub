import { ChevronDown } from 'lucide-react'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { getGrid } from '../api'
import SeasonSelect from '../components/SeasonSelect'
import Status from '../components/Status'
import { formatPoints, ordinal } from '../utils/results'
import { teamColor } from '../utils/teams'
import DriverPhoto from '../components/DriverPhoto'
import TeamLogo from '../components/TeamLogo'
import { CURRENT_YEAR } from '../utils/time'
import { useKeyedFetch } from '../utils/useKeyedFetch'

/** The grid: every team of a season with its drivers, in championship order. */
export default function Drivers() {
  const [search, setSearch] = useSearchParams()
  const year = Number(search.get('season')) || CURRENT_YEAR
  const grid = useKeyedFetch(year, () => getGrid(year))
  // Teams opened to show drivers beyond their two best placed
  const [open, setOpen] = useState(() => new Set())
  const toggle = (id) =>
    setOpen((ids) => {
      const next = new Set(ids)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  const shown = grid.data ?? grid.previous
  // Before a season starts, the backend sends last season's grid
  const season = shown?.season ?? year
  const query = season === CURRENT_YEAR ? '' : `?season=${season}`

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-black uppercase italic">{year} drivers</h1>
          {grid.data && grid.data.season !== year && (
            <p className="text-sm text-gray-400">
              The {year} season hasn&apos;t started yet: this is the {grid.data.season} grid.
            </p>
          )}
        </div>
        <SeasonSelect value={year} onChange={(y) => setSearch(y === CURRENT_YEAR ? {} : { season: y }, { replace: true })} />
      </div>

      {!shown || grid.error ? (
        <Status loading={grid.loading} error={grid.error} />
      ) : (
        <div
          className={`grid gap-4 transition-opacity sm:grid-cols-2 lg:grid-cols-3 ${
            grid.loading ? 'pointer-events-none opacity-40' : ''
          }`}
        >
          {shown.teams.map((t) => {
            const color = teamColor(t.team.id)
            // Every card shows two drivers, so the cards line up; replacements are behind "+N more"
            const expanded = open.has(t.team.id)
            const hidden = t.drivers.length - 2
            return (
              <section key={t.team.id} className="flex flex-col rounded-lg border border-f1-line bg-f1-panel">
                <Link
                  to={`/teams/${t.team.id}${query}`}
                  className="flex items-center gap-3 border-b border-f1-line px-4 py-3 transition-colors hover:bg-white/5"
                >
                  <TeamLogo id={t.team.id} name={t.team.name} height={24} />
                  <span className="min-w-0 flex-1 truncate font-semibold">{t.team.name}</span>
                  {t.position && (
                    <span className="shrink-0 text-sm text-gray-400 tabular-nums">
                      {ordinal(t.position)}, {formatPoints(t.points)} pts
                    </span>
                  )}
                </Link>
                <ul className="divide-y divide-f1-line">
                  {(expanded ? t.drivers : t.drivers.slice(0, 2)).map((d) => (
                    <li key={d.driver.id}>
                      <Link
                        to={`/drivers/${d.driver.id}${query}`}
                        className="flex items-center gap-3 px-4 py-3 transition-colors hover:bg-white/5"
                      >
                        <span className="w-7 text-right font-black italic tabular-nums" style={{ color }}>
                          {d.driver.number}
                        </span>
                        <DriverPhoto code={d.driver.code} name={d.driver.name} teamId={t.team.id} season={shown.season} size={40} />
                        <span className="min-w-0 flex-1 truncate">
                          <span className="font-semibold">{d.driver.name}</span>
                          <span className="ml-2 text-sm text-gray-400">{d.driver.code}</span>
                        </span>
                        <span className="shrink-0 text-sm text-gray-400 tabular-nums">
                          {ordinal(d.position)}, <span className="text-white">{formatPoints(d.points)}</span>
                        </span>
                      </Link>
                    </li>
                  ))}
                </ul>
                {hidden > 0 && (
                  <button
                    onClick={() => toggle(t.team.id)}
                    aria-expanded={expanded}
                    className="mt-auto flex w-full items-center justify-center gap-1.5 border-t border-f1-line py-2 text-sm text-gray-400 transition-colors hover:bg-white/5 hover:text-white"
                  >
                    {expanded ? 'Show less' : `+${hidden} more`}
                    <ChevronDown
                      size={16}
                      strokeWidth={1.75}
                      aria-hidden="true"
                      className={`transition-transform ${expanded ? 'rotate-180' : ''}`}
                    />
                  </button>
                )}
              </section>
            )
          })}
        </div>
      )}
    </div>
  )
}
