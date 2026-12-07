import { useEffect, useState } from 'react'
import { useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { getReplay, getResults, getSeason, getSessionLaps, getStrategy, getTelemetry } from '../api'
import RaceReplay from '../components/RaceReplay'
import SeasonSelect from '../components/SeasonSelect'
import Status from '../components/Status'
import StrategyChart from '../components/StrategyChart'
import TelemetryCompare from '../components/TelemetryCompare'
import { teamColor } from '../utils/teams'
import { CURRENT_YEAR, formatLapTime, isPast } from '../utils/time'

// Fetches `load()` whenever `key` changes. The response is stored with its key,
// so data from the previous key is never mistaken for the new one; it's only
// handed back as `previous`, for views that keep showing it (dimmed) while loading.
function useKeyedFetch(key, load) {
  const [state, setState] = useState({ key: null })
  useEffect(() => {
    load()
      .then((data) => setState({ key, data }))
      .catch((error) => setState({ key, error }))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key])
  return state.key === key ? state : { loading: true, previous: state.data }
}

export default function Results() {
  const params = useParams()
  const navigate = useNavigate()
  const year = Number(params.year ?? CURRENT_YEAR)
  const round = params.round ?? 'last' // no round in the URL = latest race
  const [search] = useSearchParams()
  const view = ['strategy', 'replay', 'h2h'].includes(search.get('view')) ? search.get('view') : 'classification'
  const query = view === 'classification' ? '' : `?view=${view}` // keep the tab when changing race

  const season = useKeyedFetch(year, () => getSeason(year))
  const result = useKeyedFetch(`${year}/${round}`, () => getResults(year, round))

  // Only races that have already happened can have results
  const doneRaces =
    season.data?.filter((r) => isPast(r.sessions[r.sessions.length - 1].start)) ?? []

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-black uppercase italic">
            {result.data?.name ?? 'Race'} <span className="text-f1-red">Results</span>
          </h1>
          {result.data && (
            <p className="text-sm text-gray-400">
              Round {result.data.round} · {result.data.circuit} · {result.data.date}
            </p>
          )}
        </div>
        <div className="flex gap-3">
          <select
            value={result.data?.round ?? ''}
            onChange={(e) => navigate(`/results/${year}/${e.target.value}${query}`)}
            className="max-w-56 rounded border border-f1-line bg-f1-panel px-3 py-2 font-semibold"
          >
            {!result.data && <option value="">Select race</option>}
            {doneRaces.map((r) => (
              <option key={r.round} value={r.round}>
                R{r.round} · {r.name.replace(' Grand Prix', ' GP')}
              </option>
            ))}
          </select>
          <SeasonSelect value={year} onChange={(y) => navigate(`/results/${y}${query}`)} />
        </div>
      </div>

      {result.data && (
        <div className="mb-4 flex w-fit max-w-full overflow-x-auto rounded [scrollbar-width:none] border border-f1-line bg-f1-panel p-1">
          {[
            ['classification', 'Classification', ''],
            ['strategy', 'Tyre strategy', '?view=strategy'],
            ['replay', 'Race replay', '?view=replay'],
            ['h2h', 'Head-to-head', '?view=h2h'],
          ].map(([id, label, q]) => (
            <button
              key={id}
              onClick={() => navigate(`/results/${year}/${result.data.round}${q}`)}
              className={`shrink-0 rounded px-4 py-1 text-sm font-semibold uppercase tracking-wider ${
                view === id ? 'bg-f1-red text-white' : 'text-gray-400 hover:text-white'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      )}

      {!result.data ? (
        <Status loading={result.loading} error={result.error} />
      ) : view === 'strategy' ? (
        // Uses the resolved round number ("last" -> 22)
        <StrategyTab year={year} round={result.data.round} />
      ) : view === 'replay' ? (
        <ReplayTab year={year} round={result.data.round} />
      ) : view === 'h2h' ? (
        <HeadToHeadTab year={year} round={result.data.round} />
      ) : (
        <ResultsTable rows={result.data.results} />
      )}
    </div>
  )
}

function StrategyTab({ year, round }) {
  const strategy = useKeyedFetch(`${year}/${round}`, () => getStrategy(year, round))
  return strategy.data ? (
    <StrategyChart data={strategy.data} />
  ) : (
    <Status loading={strategy.loading} error={strategy.error} />
  )
}

function ReplayTab({ year, round }) {
  const replay = useKeyedFetch(`${year}/${round}`, () => getReplay(year, round))
  return replay.data ? (
    // key: start from lap 1 again when the race changes
    <RaceReplay key={`${year}/${round}`} data={replay.data} />
  ) : (
    <Status loading={replay.loading} error={replay.error} />
  )
}

const SESSION_LABELS = {
  qualifying: 'Qualifying',
  sprint_qualifying: 'Sprint quali',
  sprint: 'Sprint',
  race: 'Race',
}

// Session and drivers live in the URL (?view=h2h&session=qualifying&a=63&b=12),
// so a comparison can be shared or bookmarked
function HeadToHeadTab({ year, round }) {
  const [search, setSearch] = useSearchParams()
  const session = SESSION_LABELS[search.get('session')] ? search.get('session') : 'qualifying'
  const laps = useKeyedFetch(`${year}/${round}/${session}`, () => getSessionLaps(year, round, session))
  const list = laps.data?.drivers ?? []
  const available = (laps.data ?? laps.previous)?.available ?? ['qualifying', 'race']

  // Default: the two fastest drivers of the session
  const has = (n) => list.some((d) => d.number === n)
  const a = has(search.get('a')) ? search.get('a') : list[0]?.number
  const b = has(search.get('b')) && search.get('b') !== a ? search.get('b') : list.find((d) => d.number !== a)?.number

  function update(changes) {
    const next = new URLSearchParams(search)
    Object.entries(changes).forEach(([k, v]) => next.set(k, v))
    setSearch(next, { replace: true })
  }

  const driverSelect = (value, other, key) => (
    <select
      value={value ?? ''}
      onChange={(e) => update({ [key]: e.target.value })}
      className="rounded border border-f1-line bg-f1-panel px-3 py-2 font-semibold"
      aria-label={key === 'a' ? 'First driver' : 'Second driver'}
    >
      {list.map((d, i) => (
        <option key={d.number} value={d.number} disabled={d.number === other}>
          P{i + 1} · {d.code} · {formatLapTime(d.lap_time)}
        </option>
      ))}
    </select>
  )

  return (
    <div>
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <div className="flex rounded border border-f1-line bg-f1-panel p-0.5">
          {Object.entries(SESSION_LABELS)
            .filter(([id]) => available.includes(id))
            .map(([id, label]) => (
              <button
                key={id}
                onClick={() => update({ session: id })}
                className={`rounded px-3 py-1.5 text-xs font-bold uppercase tracking-wider ${
                  session === id ? 'bg-white/15 text-white' : 'text-gray-400 hover:text-white'
                }`}
              >
                {label}
              </button>
            ))}
        </div>
        {list.length > 1 && (
          <div className="flex flex-wrap items-center gap-2">
            {driverSelect(a, b, 'a')}
            <button
              onClick={() => update({ a: b, b: a })}
              className="rounded px-2 py-1 text-gray-400 hover:text-white"
              title="Swap drivers"
              aria-label="Swap drivers"
            >
              ⇄
            </button>
            {driverSelect(b, a, 'b')}
          </div>
        )}
      </div>
      {list.length < 2 ? (
        <Status loading={laps.loading} error={laps.error} />
      ) : (
        <CompareView year={year} round={round} session={session} a={a} b={b} />
      )}
    </div>
  )
}

function CompareView({ year, round, session, a, b }) {
  const compare = useKeyedFetch(`${year}/${round}/${session}/${a}/${b}`, () =>
    getTelemetry(year, round, session, a, b),
  )
  const shown = compare.data ?? compare.previous
  if (!shown || compare.error) return <Status loading={compare.loading} error={compare.error} />
  // While a new comparison loads, keep the old one on screen, dimmed
  return (
    <div className={`transition-opacity ${compare.loading ? 'pointer-events-none opacity-40' : ''}`}>
      <TelemetryCompare data={shown} />
    </div>
  )
}

function PositionChange({ grid, position }) {
  const finish = Number(position)
  if (!finish || !grid) return <span className="text-gray-600">–</span> // DNF or pit-lane start
  const gained = grid - finish
  if (gained === 0) return <span className="text-gray-500">=</span>
  return gained > 0 ? (
    <span className="text-green-400">▲{gained}</span>
  ) : (
    <span className="text-red-400">▼{-gained}</span>
  )
}

function ResultsTable({ rows }) {
  return (
    <div className="overflow-x-auto rounded-lg border border-f1-line bg-f1-panel">
      <table className="w-full text-left">
        <thead className="border-b border-f1-line text-xs uppercase tracking-widest text-gray-400">
          <tr>
            <th className="w-14 px-4 py-3">Pos</th>
            <th className="px-4 py-3">Driver</th>
            <th className="hidden px-4 py-3 md:table-cell">Team</th>
            <th className="px-4 py-3 text-right">Grid</th>
            <th className="hidden px-4 py-3 text-right sm:table-cell">Laps</th>
            <th className="px-4 py-3 text-right">Time / Status</th>
            <th className="hidden px-4 py-3 text-right lg:table-cell">Fastest lap</th>
            <th className="px-4 py-3 text-right">Pts</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-f1-line">
          {rows.map((r) => {
            const finished = /^\d+$/.test(r.position)
            const fastest = r.fastest_lap_rank === 1
            return (
              <tr key={r.driver.id} className={`hover:bg-white/5 ${finished ? '' : 'text-gray-500'}`}>
                <td className="px-4 py-3 text-lg font-black">{r.position}</td>
                <td className="px-4 py-3">
                  <div className="flex items-center gap-3">
                    <span className="h-6 w-1 rounded" style={{ background: teamColor(r.team.id) }} />
                    <span className="font-bold">{r.driver.name}</span>
                    <span className="text-sm text-gray-400">{r.driver.code}</span>
                  </div>
                </td>
                <td className="hidden px-4 py-3 text-gray-400 md:table-cell">{r.team.name}</td>
                <td className="px-4 py-3 text-right tabular-nums">
                  <span className="mr-2">{r.grid || 'PL'}</span>
                  <PositionChange grid={r.grid} position={r.position} />
                </td>
                <td className="hidden px-4 py-3 text-right tabular-nums sm:table-cell">{r.laps}</td>
                <td className="px-4 py-3 text-right tabular-nums">{r.time ?? r.status}</td>
                <td
                  className={`hidden px-4 py-3 text-right tabular-nums lg:table-cell ${
                    fastest ? 'font-bold text-purple-400' : ''
                  }`}
                  title={fastest ? 'Fastest lap of the race' : undefined}
                >
                  {r.fastest_lap ?? '–'}
                </td>
                <td className="px-4 py-3 text-right font-bold tabular-nums">{r.points || ''}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
