import { useState } from 'react'
import { niceTicks, spreadLabels } from '../utils/chart'
import { clashes } from '../utils/colors'
import { teamColor } from '../utils/teams'
import { useWidth } from '../utils/useWidth'

const LEFT = 40 // y-axis labels
const TOP = 12
const BOTTOM = 26 // round numbers
const DASH = '6 3' // a team's second driver, so teammates never rely on colour alone
const LABEL_GAP = 13 // px between end-of-line labels
const DEFAULT_DRIVERS = 5
const CHIPS = 10 // legend chips shown before "more"

const points = (p) => (Number.isInteger(p) ? p : p.toFixed(1))

/** The lines to draw, one per driver or team, with their colour, dash and label. */
function series(data, kind) {
  if (kind === 'constructors') {
    // A team whose colour looks like one higher up the table gets a dashed line
    const drawn = []
    return data.constructors.map((e) => {
      const color = teamColor(e.team.id)
      const dashed = clashes(color, drawn)
      drawn.push(color)
      return { key: e.team.id, label: e.team.name, short: e.team.name, color, dashed, points: e.points }
    })
  }
  // Drivers are in championship order, so the first one seen of each team is its lead driver
  const seen = new Set()
  return data.drivers.map((e) => {
    const team = e.team?.id
    const dashed = seen.has(team)
    seen.add(team)
    return {
      key: e.driver.id,
      label: e.driver.name,
      short: e.driver.code,
      color: teamColor(team),
      dashed,
      points: e.points,
    }
  })
}

function Swatch({ color, dashed }) {
  return (
    <svg width={18} height={6} aria-hidden="true" className="shrink-0">
      <line x1={1} y1={3} x2={17} y2={3} stroke={color} strokeWidth={2.5} strokeDasharray={dashed ? '4 2' : undefined} />
    </svg>
  )
}

/** Points after every round, as a line per driver or team (with toggles and a hover tooltip). */
export default function ChampionshipChart({ data, kind, favourite }) {
  const all = series(data, kind)
  const [selected, setSelected] = useState(
    // The top of the table, plus the signed-in user's favourite
    () => new Set([...all.slice(0, kind === 'drivers' ? DEFAULT_DRIVERS : all.length).map((s) => s.key), favourite]),
  )
  const [hoverRound, setHoverRound] = useState(null) // index into data.rounds
  const [hoverKey, setHoverKey] = useState(null) // a legend chip under the pointer
  const [allChips, setAllChips] = useState(false)
  const [ref, width] = useWidth()

  const shown = all.filter((s) => selected.has(s.key))
  // The top of the table and anything selected; the rest behind "more"
  const chips = allChips ? all : all.filter((s, i) => i < CHIPS || selected.has(s.key))
  const hidden = all.length - chips.length
  const rounds = data.rounds
  const n = rounds.length
  const height = width < 640 ? 240 : 320
  const right = kind === 'drivers' ? 44 : 96 // room for the labels at the end of the lines
  const plotW = Math.max(0, width - LEFT - right)
  const plotH = height - TOP - BOTTOM

  const max = Math.max(1, ...(shown.length ? shown : all).map((s) => s.points[n - 1] ?? 0))
  const ticks = niceTicks(max, 5)
  const top = ticks[ticks.length - 1]
  const x = (i) => LEFT + (n > 1 ? (i / (n - 1)) * plotW : plotW / 2)
  const y = (p) => TOP + (1 - p / top) * plotH

  // Show every k-th round number so they don't run into each other
  const every = Math.max(1, Math.ceil(n / Math.max(1, plotW / 28)))

  const ends = spreadLabels(
    shown.map((s) => y(s.points[n - 1])),
    LABEL_GAP,
    TOP,
    TOP + plotH,
  )

  const toggle = (key) =>
    setSelected((old) => {
      const next = new Set(old)
      if (next.has(key)) next.delete(key)
      else next.add(key)
      return next
    })

  function pointerTo(clientX, rect) {
    if (!n) return
    const i = Math.round(((clientX - rect.left - LEFT) / plotW) * (n - 1))
    setHoverRound(Math.min(n - 1, Math.max(0, i)))
  }

  function onKeyDown(e) {
    if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
      e.preventDefault()
      const step = e.key === 'ArrowRight' ? 1 : -1
      setHoverRound((i) => Math.min(n - 1, Math.max(0, (i ?? (step > 0 ? -1 : n)) + step)))
    } else if (e.key === 'Escape') {
      setHoverRound(null)
    }
  }

  const isTop5 = kind === 'drivers' && shown.length === Math.min(DEFAULT_DRIVERS, all.length) &&
    all.slice(0, DEFAULT_DRIVERS).every((s) => selected.has(s.key))

  return (
    <section className="mb-6 rounded-lg border border-f1-line bg-f1-panel p-4 md:p-5">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="font-semibold">Points through the season</h2>
        {/* Shortcuts only when there are more lines than are shown at first */}
        {all.length > DEFAULT_DRIVERS && (
          <div className="flex gap-1 text-sm">
            {kind === 'drivers' && (
              <button
                onClick={() => setSelected(new Set(all.slice(0, DEFAULT_DRIVERS).map((s) => s.key)))}
                className={`rounded px-2 py-0.5 transition-colors ${isTop5 ? 'bg-white/10 text-white' : 'text-gray-400 hover:text-white'}`}
              >
                Top 5
              </button>
            )}
            <button
              onClick={() => setSelected(new Set(all.map((s) => s.key)))}
              className={`rounded px-2 py-0.5 transition-colors ${shown.length === all.length ? 'bg-white/10 text-white' : 'text-gray-400 hover:text-white'}`}
            >
              All
            </button>
          </div>
        )}
      </div>

      {/* Legend: also the toggles */}
      <div className="mb-3 flex flex-wrap gap-1.5">
        {chips.map((s) => {
          const on = selected.has(s.key)
          return (
            <button
              key={s.key}
              onClick={() => toggle(s.key)}
              onPointerEnter={() => on && setHoverKey(s.key)}
              onPointerLeave={() => setHoverKey(null)}
              aria-pressed={on}
              title={s.label}
              className={`flex items-center gap-1.5 rounded border px-2 py-0.5 text-xs transition-colors ${
                on ? 'border-f1-line bg-f1-dark text-white' : 'border-transparent text-gray-500 hover:text-gray-300'
              }`}
            >
              <Swatch color={on ? s.color : '#4b4b57'} dashed={s.dashed} />
              {s.short}
            </button>
          )
        })}
        {hidden > 0 || allChips ? (
          <button
            onClick={() => setAllChips((v) => !v)}
            className="rounded px-2 py-0.5 text-xs text-gray-400 transition-colors hover:text-white"
          >
            {allChips ? 'Fewer' : `+${hidden} more`}
          </button>
        ) : null}
      </div>

      <div ref={ref} className="relative">
        {width > 0 && (
          <svg
            width={width}
            height={height}
            className="block touch-none outline-none focus-visible:ring-1 focus-visible:ring-gray-500"
            tabIndex={0}
            role="img"
            aria-label={`${kind === 'drivers' ? "Drivers'" : "Constructors'"} points after each round. Use the arrow keys to step through the rounds.`}
            onPointerMove={(e) => pointerTo(e.clientX, e.currentTarget.getBoundingClientRect())}
            onPointerLeave={() => setHoverRound(null)}
            onKeyDown={onKeyDown}
            onBlur={() => setHoverRound(null)}
          >
            {ticks.map((t) => (
              <g key={t}>
                <line x1={LEFT} x2={LEFT + plotW} y1={y(t)} y2={y(t)} stroke="#ffffff" strokeOpacity={t ? 0.06 : 0.15} />
                <text x={LEFT - 8} y={y(t)} dy="0.32em" textAnchor="end" className="fill-gray-500 text-[11px] tabular-nums">
                  {t}
                </text>
              </g>
            ))}
            {rounds.map((r, i) =>
              i % every === 0 || i === n - 1 ? (
                <text key={r.round} x={x(i)} y={height - 8} textAnchor="middle" className="fill-gray-500 text-[11px] tabular-nums">
                  {r.round}
                </text>
              ) : null,
            )}

            {hoverRound != null && (
              <line x1={x(hoverRound)} x2={x(hoverRound)} y1={TOP} y2={TOP + plotH} stroke="#ffffff" strokeOpacity={0.3} />
            )}

            {shown.map((s, k) => {
              const faded = hoverKey && hoverKey !== s.key
              return (
                <g key={s.key} opacity={faded ? 0.2 : 1} className="transition-opacity">
                  <path
                    d={s.points.map((p, i) => `${i ? 'L' : 'M'}${x(i)},${y(p)}`).join('')}
                    fill="none"
                    stroke={s.color}
                    strokeWidth={2}
                    strokeDasharray={s.dashed ? DASH : undefined}
                    strokeLinejoin="round"
                  />
                  <text x={x(n - 1) + 8} y={ends[k]} dy="0.32em" className="fill-gray-300 text-[11px] font-medium">
                    {s.short}
                  </text>
                  {hoverRound != null && (
                    <circle cx={x(hoverRound)} cy={y(s.points[hoverRound])} r={3.5} fill={s.color} stroke="#15151e" strokeWidth={2} />
                  )}
                </g>
              )
            })}
          </svg>
        )}
        {hoverRound != null && shown.length > 0 && (
          <Tooltip round={rounds[hoverRound]} index={hoverRound} shown={shown} left={x(hoverRound)} flip={x(hoverRound) > width / 2} />
        )}
      </div>

      {data.contention && <Contention data={data} kind={kind} all={all} />}
    </section>
  )
}

function Tooltip({ round, index, shown, left, flip }) {
  const rows = [...shown].sort((a, b) => b.points[index] - a.points[index])
  const leader = rows[0].points[index]
  return (
    <div
      className="pointer-events-none absolute top-2 z-10 w-64 rounded-md border border-f1-line bg-f1-dark/95 p-2.5 text-xs shadow-lg"
      style={flip ? { right: `calc(100% - ${left - 12}px)` } : { left: left + 12 }}
    >
      <p className="font-semibold">Round {round.round}{round.name ? `, ${round.name}` : ''}</p>
      {round.sprint && <p className="text-gray-400">Sprint weekend</p>}
      <ul className="mt-1.5 space-y-0.5">
        {rows.slice(0, 10).map((s) => (
          <li key={s.key} className="flex items-center gap-2">
            <Swatch color={s.color} dashed={s.dashed} />
            <span className="truncate">{s.label}</span>
            <span className="ml-auto font-semibold tabular-nums">{points(s.points[index])}</span>
            <span className="w-9 text-right tabular-nums text-gray-500">
              {s.points[index] === leader ? '' : `−${points(leader - s.points[index])}`}
            </span>
          </li>
        ))}
      </ul>
      {rows.length > 10 && <p className="mt-1 text-gray-500">and {rows.length - 10} more</p>}
    </div>
  )
}

/** For a season still running: how many points are left, and who can still win the title. */
function Contention({ data, kind, all }) {
  const { races_left: races, sprints_left: sprints } = data.contention
  const { available, ids } = data.contention[kind]
  const alive = new Set(ids)
  const contenders = all.filter((s) => alive.has(s.key))
  const out = all.length - contenders.length
  const plural = (count, word) => `${count} ${word}${count === 1 ? '' : 's'}`

  return (
    <div className="mt-4 border-t border-f1-line pt-4 text-sm">
      <p className="text-gray-300">
        {plural(races, 'race')}
        {sprints > 0 && ` and ${plural(sprints, 'sprint')}`} left, with up to {available} points still to
        win {kind === 'drivers' ? 'for a driver' : 'for a team'}.
      </p>
      <p className="mt-2 text-gray-400">
        {contenders.length === 1
          ? `${contenders[0].label} has the title won.`
          : 'Can still win the title (or tie on points with the leader):'}
      </p>
      {contenders.length > 1 && (
        <ul className="mt-2 flex flex-wrap gap-1.5">
          {contenders.map((s) => (
            <li key={s.key} className="flex items-center gap-1.5 rounded border border-f1-line bg-f1-dark px-2 py-0.5 text-xs">
              <Swatch color={s.color} dashed={s.dashed} />
              {s.label}, {points(s.points[s.points.length - 1])}
            </li>
          ))}
        </ul>
      )}
      {out > 0 && contenders.length > 1 && (
        <p className="mt-2 text-xs text-gray-500">{plural(out, kind === 'drivers' ? 'driver' : 'team')} can no longer win.</p>
      )}
    </div>
  )
}
