import { ChevronDown, ChevronRight, Lock } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import { getLeaderboard, getMyPredictions, getNextPrediction, getPrediction, getSeason, savePrediction } from '../api'
import Status from '../components/Status'
import { useAuth } from '../context/AuthContext'
import { MAX_POINTS, PODIUM, SLOTS, isExact, pickProblem } from '../utils/predictions'
import { teamColor } from '../utils/teams'
import { formatLocal, timeLeft } from '../utils/time'

const select =
  'w-full rounded-lg border border-f1-line bg-f1-dark px-3 py-2 outline-none transition-colors focus:border-gray-400 disabled:opacity-60'

function TeamBar({ team, className = 'h-5' }) {
  // No driver picked yet: a faint placeholder rather than the grey of an unknown team
  return (
    <span
      className={`w-1 shrink-0 rounded ${team ? '' : 'bg-f1-line'} ${className}`}
      style={team ? { backgroundColor: teamColor(team.id) } : undefined}
    />
  )
}

/** "/predict" opens the race to predict now; "/predict/2026/23" a given race. */
export default function Predict() {
  const { year, round } = useParams()
  const navigate = useNavigate()
  const [error, setError] = useState(null)

  useEffect(() => {
    if (year && round) return
    getNextPrediction()
      .then(({ season, round: r }) => navigate(`/predict/${season}/${r}`, { replace: true }))
      .catch(setError)
  }, [year, round, navigate])

  if (!year || !round) return <Status loading={!error} error={error} />
  // Keyed, so changing race starts fresh (no picks from the last race left in the form)
  return <RacePredictions key={`${year}-${round}`} year={Number(year)} round={Number(round)} />
}

function RacePredictions({ year, round }) {
  const { user, loading: authLoading } = useAuth()
  const navigate = useNavigate()
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [races, setRaces] = useState(null)
  const [saved, setSaved] = useState(0) // bumped after saving, to refresh the leaderboard
  const [reload, setReload] = useState(0) // bumped to fetch the race again

  // Picks depend on who's signed in, so reload when that changes
  const userId = user?.id
  useEffect(() => {
    if (authLoading) return
    let current = true
    getPrediction(year, round)
      .then((d) => current && setData(d))
      .catch((e) => current && setError(e))
    return () => {
      current = false
    }
  }, [year, round, userId, authLoading, reload])

  useEffect(() => {
    getSeason(year).then(setRaces).catch(() => setRaces([]))
  }, [year])

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-black uppercase italic">Predictions</h1>
          <p className="mt-1 text-sm text-gray-400">
            Pick the podium, pole and fastest lap before qualifying. Up to {MAX_POINTS} points a race.
          </p>
        </div>
        <select
          value={round}
          onChange={(e) => navigate(`/predict/${year}/${e.target.value}`)}
          className="rounded border border-f1-line bg-f1-panel px-3 py-2 text-sm"
          aria-label="Race"
        >
          {!races && <option value={round}>Round {round}</option>}
          {races?.map((r) => (
            <option key={r.round} value={r.round}>
              R{r.round} {r.name.replace('Grand Prix', 'GP')}
            </option>
          ))}
        </select>
      </div>

      {!data ? (
        <Status loading={!error} error={error} />
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
          <div className="space-y-6">
            <RaceCard data={data} />
            {data.locked ? (
              <YourResult data={data} signedIn={Boolean(user)} />
            ) : (
              <PicksForm
                data={data}
                user={user}
                onSaved={(picks) => {
                  setData((d) => ({ ...d, picks, count: d.picks ? d.count : d.count + 1 }))
                  setSaved((n) => n + 1)
                }}
                onLocked={() => setReload((n) => n + 1)}
              />
            )}
            {data.players && <Players data={data} />}
          </div>
          <div className="space-y-6">
            <Leaderboard year={year} refresh={saved} />
            {user && <History year={year} current={round} refresh={saved} />}
          </div>
        </div>
      )}
    </div>
  )
}

function RaceCard({ data }) {
  // Re-render every 30 s so the countdown keeps moving
  const [, setTick] = useState(0)
  useEffect(() => {
    const id = setInterval(() => setTick((t) => t + 1), 30_000)
    return () => clearInterval(id)
  }, [])
  const left = timeLeft(data.lock_at)
  return (
    <section className="rounded-xl border border-l-4 border-f1-line border-l-f1-red bg-f1-panel p-5">
      <p className="text-sm text-gray-400">
        Round {data.round} of the {data.season} season, {data.locality}, {data.country}
      </p>
      <h2 className="mt-1 text-2xl font-semibold">{data.name}</h2>
      <p className="mt-3 flex items-center gap-2 text-sm">
        {data.locked ? (
          <>
            <Lock size={15} strokeWidth={1.75} className="text-gray-400" aria-hidden="true" />
            <span className="text-gray-300">
              Picks closed when qualifying started, {formatLocal(data.lock_at)}.
            </span>
          </>
        ) : (
          <span className="text-gray-300">
            Picks close when qualifying starts, {formatLocal(data.lock_at)}{' '}
            <span className="font-semibold text-white">
              (in {left.d > 0 && `${left.d} d `}
              {left.h} h {left.m} min)
            </span>
          </span>
        )}
      </p>
      <p className="mt-1 text-sm text-gray-500">
        {data.count === 0 ? 'No predictions yet.' : `${data.count} ${data.count === 1 ? 'player has' : 'players have'} predicted.`}
      </p>
    </section>
  )
}

function PicksForm({ data, user, onSaved, onLocked }) {
  const empty = Object.fromEntries(SLOTS.map((s) => [s.key, '']))
  const [picks, setPicks] = useState({ ...empty, ...data.picks })
  const [status, setStatus] = useState(null) // { ok, text }
  const [busy, setBusy] = useState(false)
  const location = useLocation()
  const problem = pickProblem(picks)
  const changed = SLOTS.some((s) => picks[s.key] !== (data.picks?.[s.key] ?? ''))
  const byId = Object.fromEntries(data.entrants.map((d) => [d.id, d]))

  async function save(e) {
    e.preventDefault()
    setBusy(true)
    setStatus(null)
    try {
      await savePrediction(data.season, data.round, picks)
      onSaved(picks)
      setStatus({ ok: true, text: 'Saved. You can change your picks until qualifying starts.' })
    } catch (err) {
      setBusy(false)
      if (err.status === 409) return onLocked() // qualifying started: show the locked view
      setStatus({ ok: false, text: err.message })
      return
    }
    setBusy(false)
  }

  return (
    <form onSubmit={save} className="rounded-xl border border-f1-line bg-f1-panel p-5">
      <h2 className="font-semibold">{data.picks ? 'Your picks' : 'Make your picks'}</h2>
      <div className="mt-4 space-y-3">
        {SLOTS.map((slot) => {
          // The other podium picks can't be chosen again for this podium place
          const taken = PODIUM.includes(slot.key)
            ? new Set(PODIUM.filter((k) => k !== slot.key).map((k) => picks[k]))
            : new Set()
          return (
            <label key={slot.key} className="grid grid-cols-[6.5rem_0.25rem_1fr] items-center gap-3 text-sm">
              <span className="font-medium text-gray-300">{slot.label}</span>
              <TeamBar team={byId[picks[slot.key]]?.team} className="h-8" />
              <select
                value={picks[slot.key]}
                onChange={(e) => setPicks((p) => ({ ...p, [slot.key]: e.target.value }))}
                className={select}
              >
                <option value="">Choose a driver</option>
                {data.entrants.map((d) => (
                  <option key={d.id} value={d.id} disabled={taken.has(d.id)}>
                    {d.name}
                    {d.team ? `, ${d.team.name}` : ''}
                  </option>
                ))}
              </select>
            </label>
          )
        })}
      </div>

      <div className="mt-5 flex flex-wrap items-center gap-3">
        {user ? (
          <button
            type="submit"
            disabled={busy || Boolean(problem) || !changed}
            className="rounded-lg bg-f1-red px-5 py-2 font-semibold transition-colors hover:bg-red-700 disabled:opacity-50"
          >
            {data.picks ? 'Save changes' : 'Save picks'}
          </button>
        ) : (
          <Link
            to={`/login?next=${encodeURIComponent(location.pathname)}`}
            className="rounded-lg bg-f1-red px-5 py-2 font-semibold transition-colors hover:bg-red-700"
          >
            Sign in to save your picks
          </Link>
        )}
        {status ? (
          <p role="status" className={`text-sm ${status.ok ? 'text-gray-300' : 'text-f1-red'}`}>
            {status.text}
          </p>
        ) : (
          user && changed && problem && <p className="text-sm text-gray-500">{problem}</p>
        )}
      </div>
      <p className="mt-4 text-xs text-gray-500">
        Scoring: 10 for a podium driver in the exact place, 5 in the wrong place, 5 more for the exact
        podium, 5 for pole, 5 for fastest lap.
      </p>
    </form>
  )
}

function Driver({ id, byId }) {
  const d = byId[id]
  if (!id) return <span className="text-gray-500">–</span>
  return (
    <span className="flex min-w-0 items-center gap-2">
      <TeamBar team={d?.team} className="h-4" />
      {/* Codes on phones, where full names don't fit two to a row */}
      <span className="sm:hidden">{d?.code ?? id}</span>
      <span className="hidden truncate sm:inline">{d?.name ?? id}</span>
    </span>
  )
}

function YourResult({ data, signedIn }) {
  const byId = Object.fromEntries(data.entrants.map((d) => [d.id, d]))
  if (!data.picks) {
    return (
      <section className="rounded-xl border border-f1-line bg-f1-panel p-5 text-sm text-gray-400">
        {signedIn ? "You didn't predict this race." : 'Sign in to see your predictions.'}
      </section>
    )
  }
  const points = data.score?.points
  return (
    <section className="rounded-xl border border-f1-line bg-f1-panel p-5">
      <div className="flex items-baseline justify-between gap-3">
        <h2 className="font-semibold">Your picks</h2>
        {data.score ? (
          <p className="text-sm text-gray-400">
            <span className="text-2xl font-semibold text-white tabular-nums">{data.score.total}</span> of {MAX_POINTS}{' '}
            points
          </p>
        ) : (
          <p className="text-sm text-gray-400">Waiting for the race result</p>
        )}
      </div>
      <table className="mt-3 w-full table-fixed text-sm">
        <thead className="text-left text-xs font-medium text-gray-400">
          <tr>
            <th className="w-24 py-2 font-medium" />
            <th className="py-2 font-medium">You picked</th>
            {data.outcome && <th className="py-2 font-medium">Result</th>}
            {points && <th className="w-14 py-2 text-right font-medium">Points</th>}
          </tr>
        </thead>
        <tbody className="divide-y divide-f1-line">
          {SLOTS.map((slot) => (
            <tr key={slot.key}>
              <td className="py-2 text-gray-400">{slot.label}</td>
              <td className="py-2 pr-2">
                <Driver id={data.picks[slot.key]} byId={byId} />
              </td>
              {data.outcome && (
                <td className="py-2 pr-2">
                  <Driver id={data.outcome[slot.key]} byId={byId} />
                </td>
              )}
              {points && (
                <td
                  className={`py-2 text-right font-semibold tabular-nums ${
                    isExact(slot.key, points[slot.key]) ? 'text-purple-400' : points[slot.key] ? '' : 'text-gray-500'
                  }`}
                >
                  {points[slot.key]}
                </td>
              )}
            </tr>
          ))}
          {points?.bonus > 0 && (
            <tr>
              <td className="py-2 text-gray-400" colSpan={data.outcome ? 3 : 2}>
                Exact podium bonus
              </td>
              <td className="py-2 text-right font-semibold text-purple-400 tabular-nums">{points.bonus}</td>
            </tr>
          )}
        </tbody>
      </table>
      {points && <p className="mt-3 text-xs text-gray-500">Full points for a pick in purple.</p>}
    </section>
  )
}

function Players({ data }) {
  const byId = Object.fromEntries(data.entrants.map((d) => [d.id, d]))
  const code = (id) => byId[id]?.code ?? '–'
  if (!data.players.length) return null
  return (
    <section className="overflow-x-auto rounded-xl border border-f1-line bg-f1-panel">
      <h2 className="px-5 pt-4 font-semibold">Everyone's picks</h2>
      <table className="mt-2 w-full text-left text-sm">
        <thead className="border-b border-f1-line text-xs text-gray-400">
          <tr>
            <th className="px-5 py-2 font-medium">Player</th>
            {SLOTS.map((s) => (
              <th key={s.key} className="px-2 py-2 font-medium">
                {s.short}
              </th>
            ))}
            {data.outcome && <th className="px-5 py-2 text-right font-medium">Points</th>}
          </tr>
        </thead>
        <tbody className="divide-y divide-f1-line">
          {data.players.map((p, i) => (
            <tr key={i} className={p.me ? 'bg-white/5' : ''}>
              <td className="max-w-40 truncate px-5 py-2 font-medium">
                {p.name}
                {p.me && <span className="ml-1.5 text-xs text-gray-400">(you)</span>}
              </td>
              {SLOTS.map((s) => (
                <td
                  key={s.key}
                  className={`px-2 py-2 tabular-nums ${
                    p.score && isExact(s.key, p.score.points[s.key]) ? 'font-semibold text-purple-400' : ''
                  }`}
                >
                  {code(p.picks[s.key])}
                </td>
              ))}
              {data.outcome && (
                <td className="px-5 py-2 text-right font-semibold tabular-nums">{p.score?.total ?? '–'}</td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  )
}

function Leaderboard({ year, refresh }) {
  const { user } = useAuth()
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [open, setOpen] = useState(null) // the expanded player's index

  const userId = user?.id
  useEffect(() => {
    getLeaderboard(year).then(setData).catch(setError)
  }, [year, refresh, userId])

  return (
    <aside className="h-fit rounded-xl border border-f1-line bg-f1-panel">
      <h2 className="px-5 pt-4 font-semibold">{year} leaderboard</h2>
      {!data ? (
        <div className="px-5 pb-4">
          <Status loading={!error} error={error} />
        </div>
      ) : data.players.length === 0 ? (
        <p className="px-5 pt-2 pb-5 text-sm text-gray-400">
          No scores yet. They appear here after each race.
        </p>
      ) : (
        <ol className="mt-2 divide-y divide-f1-line pb-1 text-sm">
          {data.players.map((p, i) => (
            <li key={i} className={p.me ? 'bg-white/5' : ''}>
              <button
                onClick={() => setOpen(open === i ? null : i)}
                aria-expanded={open === i}
                className="grid w-full grid-cols-[1.75rem_1fr_auto_1rem] items-center gap-2 px-5 py-2.5 text-left transition-colors hover:bg-white/5"
              >
                <span className="tabular-nums text-gray-400">{p.rank}</span>
                <span className="truncate font-medium">
                  {p.name}
                  {p.me && <span className="ml-1.5 text-xs text-gray-400">(you)</span>}
                </span>
                <span className="font-semibold tabular-nums">{p.total}</span>
                {open === i ? (
                  <ChevronDown size={14} className="text-gray-500" aria-hidden="true" />
                ) : (
                  <ChevronRight size={14} className="text-gray-500" aria-hidden="true" />
                )}
              </button>
              {open === i && (
                <ul className="space-y-1 px-5 pb-3 pl-14 text-xs text-gray-400">
                  {data.rounds.map((r) => (
                    <li key={r.round} className="flex justify-between gap-3">
                      <span className="truncate">
                        R{r.round} {r.name}
                      </span>
                      <span className="tabular-nums text-gray-300">{p.scores[r.round] ?? '–'}</span>
                    </li>
                  ))}
                  <li className="pt-1 text-gray-500">
                    {p.played} {p.played === 1 ? 'race' : 'races'} played
                  </li>
                </ul>
              )}
            </li>
          ))}
        </ol>
      )}
    </aside>
  )
}

function History({ year, current, refresh }) {
  const [data, setData] = useState(null)
  useEffect(() => {
    getMyPredictions(year).then(setData).catch(() => setData(null))
  }, [year, refresh])

  if (!data?.predictions.length) return null
  return (
    <section className="rounded-xl border border-f1-line bg-f1-panel pb-1">
      <h2 className="px-5 pt-4 font-semibold">Your {year} predictions</h2>
      <ul className="mt-2 divide-y divide-f1-line text-sm">
        {data.predictions.map((p) => (
          <li key={p.round}>
            <Link
              to={`/predict/${year}/${p.round}`}
              aria-current={p.round === current ? 'page' : undefined}
              className={`flex justify-between gap-3 px-5 py-2.5 transition-colors hover:bg-white/5 ${
                p.round === current ? 'bg-white/10' : ''
              }`}
            >
              <span className="truncate">
                <span className="text-gray-400">R{p.round}</span> {p.name}
              </span>
              <span className={`tabular-nums ${p.score ? 'font-semibold' : 'text-gray-500'}`}>
                {p.score ? p.score.total : 'Pending'}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}
