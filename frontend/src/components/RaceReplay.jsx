import { useEffect, useMemo, useState } from 'react'
import { teamColor } from '../utils/teams'
import { compound } from '../utils/tyres'
import { EventLine } from './RaceEvents'
import ReplayTrackMap from './ReplayTrackMap'

const ROW = 36 // px per leaderboard row; rows slide by multiples of this
// Milliseconds per lap. 1× = one lap per second.
const SPEEDS = [
  { label: '0.25×', ms: 4000 },
  { label: '0.5×', ms: 2000 },
  { label: '1×', ms: 1000 },
  { label: '2×', ms: 500 },
  { label: '4×', ms: 250 },
]

// Track status on each lap, worked out from the race control messages:
// a Safety Car / VSC / red flag lasts until the message that ends it.
function trackStatus(laps) {
  let status = null
  return laps.map((frame) => {
    let current = status
    for (const raw of frame.events) {
      const msg = raw.toUpperCase()
      if (msg.includes('RED FLAG')) current = status = 'RED'
      // Older seasons write it out; since 2025-26 race control says "VSC DEPLOYED"
      else if (msg.includes('VIRTUAL SAFETY CAR DEPLOYED') || msg.includes('VSC DEPLOYED')) current = status = 'VSC'
      else if (msg.includes('VSC ENDING') || msg.includes('VIRTUAL SAFETY CAR ENDING')) {
        current = 'VSC'
        status = null // green again from the next lap
      } else if (msg.includes('SAFETY CAR DEPLOYED')) current = status = 'SC'
      else if (msg.includes('SAFETY CAR IN THIS LAP')) {
        current = 'SC'
        status = null
      }
    }
    return current
  })
}

const STATUS_STYLE = {
  SC: { label: 'Safety Car', className: 'bg-yellow-400 text-black' },
  VSC: { label: 'Virtual Safety Car', className: 'bg-yellow-400/80 text-black' },
  RED: { label: 'Red flag', className: 'bg-f1-red text-white' },
}

function formatGap(row, index, lap) {
  if (row.out) return 'OUT'
  if (index === 0) return `Lap ${lap}`
  if (row.laps_down > 0) return `+${row.laps_down} lap${row.laps_down > 1 ? 's' : ''}`
  return row.gap == null ? '–' : `+${row.gap.toFixed(3)}`
}

function Change({ now, before }) {
  if (before == null || before === now) return <span className="text-gray-600">–</span>
  const gained = before - now
  return gained > 0 ? (
    <span className="text-green-400">▲{gained}</span>
  ) : (
    <span className="text-red-400">▼{-gained}</span>
  )
}

function TyreDot({ name, age }) {
  if (!name) return null
  const c = compound(name)
  return (
    <span className="flex items-center gap-1.5" title={`${name.toLowerCase()}, ${age} laps old`}>
      <span
        className={`flex h-5 w-5 items-center justify-center rounded-full text-[10px] font-black ${c.text}`}
        style={{ backgroundColor: c.color }}
      >
        {c.letter}
      </span>
      <span className="w-5 text-xs tabular-nums text-gray-400">{age}</span>
    </span>
  )
}

// Stewards' decisions and retirements get a tick above the lap bar
const MARKED = new Set(['penalty', 'disqualified', 'after_race', 'retired', 'did_not_start'])

function Timeline({ laps, statuses, events, drivers, index, onChange }) {
  const total = laps.length
  const marks = events.filter((e) => MARKED.has(e.kind))
  return (
    <div>
      <div className="relative h-2" aria-hidden="true">
        {marks.map((e, i) => (
          <span
            key={i}
            title={`Lap ${e.lap}: ${e.cars.map((c) => drivers[c]?.code).filter(Boolean).join(', ')} ${e.text}`}
            className={`absolute bottom-0 h-2 w-0.5 rounded-full ${e.kind === 'penalty' || e.kind === 'disqualified' ? 'bg-red-400' : 'bg-gray-400'}`}
            style={{ left: `${((e.lap - 0.5) / total) * 100}%` }}
          />
        ))}
      </div>
      <input
        type="range"
        min={0}
        max={total - 1}
        value={index}
        onChange={(e) => onChange(Number(e.target.value))}
        className="w-full accent-f1-red"
        aria-label="Lap"
      />
      {/* Coloured bands under the slider: where the SC / VSC / red flag happened */}
      <div className="relative h-1.5 rounded bg-f1-dark">
        {statuses.map((s, i) =>
          s ? (
            <span
              key={i}
              title={`Lap ${laps[i].lap}: ${STATUS_STYLE[s].label}`}
              className={`absolute top-0 h-full ${s === 'RED' ? 'bg-f1-red' : 'bg-yellow-400'}`}
              style={{ left: `${(i / total) * 100}%`, width: `${100 / total}%` }}
            />
          ) : null,
        )}
      </div>
    </div>
  )
}

export default function RaceReplay({ data, startLap = null }) {
  const { laps, drivers } = data
  const events = data.events ?? []
  // ?lap=N (from the race events timeline) opens the replay at that lap
  const [index, setIndex] = useState(() => Math.max(0, laps.findIndex((f) => f.lap === startLap)))
  const [playing, setPlaying] = useState(false)
  const [speed, setSpeed] = useState(SPEEDS[2]) // 1×
  const [focus, setFocus] = useState(null) // car highlighted on both the map and the board
  const statuses = useMemo(() => trackStatus(laps), [laps])

  const frame = laps[index]
  const previous = index > 0 ? laps[index - 1] : null
  const positionBefore = useMemo(
    () => Object.fromEntries((previous?.order ?? []).map((r, i) => [r.number, i + 1])),
    [previous],
  )
  const status = statuses[index]
  const finished = index === laps.length - 1
  const running = playing && !finished // stops by itself at the chequered flag

  // Advance one lap per tick while playing
  useEffect(() => {
    if (!running) return
    const timer = setInterval(() => setIndex((i) => Math.min(i + 1, laps.length - 1)), speed.ms)
    return () => clearInterval(timer)
  }, [running, speed, laps.length])

  function togglePlay() {
    if (finished) {
      setIndex(0) // replay from the start
      setPlaying(true)
    } else setPlaying(!running)
  }

  function seek(i) {
    setPlaying(false) // dragging the slider pauses playback
    setIndex(i)
  }

  return (
    <div className="rounded-lg border border-f1-line bg-f1-panel p-4 md:p-6">
      {/* Controls */}
      <div className="mb-3 flex flex-wrap items-center gap-3">
        <button
          onClick={togglePlay}
          className="w-24 rounded-lg bg-f1-red px-4 py-1.5 text-sm font-semibold transition-colors hover:bg-red-700"
        >
          {running ? 'Pause' : finished ? 'Replay' : 'Play'}
        </button>
        <div className="flex rounded border border-f1-line p-0.5">
          {SPEEDS.map((s) => (
            <button
              key={s.label}
              onClick={() => setSpeed(s)}
              className={`rounded px-2.5 py-1 text-xs font-medium transition-colors ${
                speed === s ? 'bg-white/15 text-white' : 'text-gray-400 hover:text-white'
              }`}
            >
              {s.label}
            </button>
          ))}
        </div>
        <div className="text-lg font-semibold tabular-nums">
          Lap {frame.lap}
          <span className="text-gray-500">/{data.total_laps}</span>
        </div>
        {finished && (
          <span className="rounded bg-white px-2 py-0.5 text-xs font-semibold text-black">
            Chequered flag
          </span>
        )}
        {status && (
          <span
            className={`rounded px-2 py-0.5 text-xs font-semibold ${STATUS_STYLE[status].className}`}
          >
            {STATUS_STYLE[status].label}
          </span>
        )}
      </div>

      <Timeline laps={laps} statuses={statuses} events={events} drivers={drivers} index={index} onChange={seek} />

      {/* What happened on this lap: Safety Car, investigations, penalties, retirements */}
      <ul className="mt-2 min-h-10">
        {events
          .filter((e) => e.lap === frame.lap)
          .map((e, i) => (
            <EventLine key={i} event={e} drivers={drivers} year={data.season} />
          ))}
      </ul>

      <div className="mt-2 grid gap-6 lg:grid-cols-5">
        {data.track && (
          <div className="lg:order-2 lg:col-span-2">
            <div className="lg:sticky lg:top-20">
              <ReplayTrackMap
                data={data}
                order={frame.order}
                // While playing, the cars drive from this lap's moment to the next one;
                // the board moves on to the next lap as the leader reaches the line
                frameTime={running ? laps[index + 1].time : frame.time}
                fromTime={running ? frame.time : null}
                durationMs={speed.ms}
                focus={focus}
                onFocus={setFocus}
              />
              <p className="mt-2 text-center text-xs text-gray-500">
                Positions estimated from lap timing. Hover a car or a row to highlight it.
              </p>
            </div>
          </div>
        )}
        <div className={data.track ? 'lg:order-1 lg:col-span-3' : 'lg:col-span-5'}>
          {/* Leaderboard */}
          <div className="grid grid-cols-[2.5rem_2.5rem_1fr_6rem_4.5rem_3.5rem_2.5rem] gap-x-2 border-b border-f1-line px-2 pb-2 text-xs text-gray-500 max-sm:grid-cols-[2.5rem_1fr_6rem_3.5rem]">
            <span>Pos</span>
            <span className="max-sm:hidden" />
            <span>Driver</span>
            <span className="text-right">Gap</span>
            <span className="text-right max-sm:hidden">Int</span>
            <span>Tyre</span>
            <span className="max-sm:hidden" />
          </div>
          <div className="relative" style={{ height: frame.order.length * ROW }}>
            {frame.order.map((row, i) => {
              const d = drivers[row.number]
              return (
                <div
                  key={row.number}
                  onPointerEnter={() => setFocus(row.number)}
                  onPointerLeave={() => setFocus(null)}
                  className={`absolute inset-x-0 grid grid-cols-[2.5rem_2.5rem_1fr_6rem_4.5rem_3.5rem_2.5rem] items-center gap-x-2 border-b border-f1-line/50 px-2 transition-transform ease-in-out max-sm:grid-cols-[2.5rem_1fr_6rem_3.5rem] ${
                    row.out ? 'text-gray-600' : ''
                  } ${focus === row.number ? 'bg-[#2c2c3a]' : 'bg-f1-panel'}`}
                  style={{
                    height: ROW,
                    transform: `translateY(${i * ROW}px)`,
                    // Finish sliding before the next lap arrives
                    transitionDuration: `${Math.min(500, speed.ms * 0.7)}ms`,
                    // Cars moving up are drawn on top of the ones they pass
                    zIndex: positionBefore[row.number] > i + 1 ? 1 : 0,
                  }}
                >
                  <span className="font-semibold tabular-nums">{row.out ? '' : i + 1}</span>
                  <span className="text-xs tabular-nums max-sm:hidden">
                    {!row.out && <Change now={i + 1} before={positionBefore[row.number]} />}
                  </span>
                  <span className="flex min-w-0 items-center gap-2">
                    <span className="h-5 w-1 shrink-0 rounded" style={{ background: teamColor(d.team.id) }} />
                    <span className="font-semibold">{d.code}</span>
                    <span className="truncate text-sm text-gray-400 max-md:hidden">{d.name}</span>
                  </span>
                  <span className="text-right text-sm tabular-nums">{formatGap(row, i, frame.lap)}</span>
                  <span className="text-right text-sm tabular-nums text-gray-400 max-sm:hidden">
                    {row.interval == null ? '' : `+${row.interval.toFixed(3)}`}
                  </span>
                  <span>{!row.out && <TyreDot name={row.compound} age={row.tyre_age} />}</span>
                  <span className="max-sm:hidden">
                    {row.pit && (
                      <span className="rounded bg-white px-1 text-[11px] font-semibold text-black">PIT</span>
                    )}
                  </span>
                </div>
              )
            })}
          </div>
        </div>
      </div>

      <p className="mt-3 text-xs text-gray-500">
        Order at the line at the end of each lap, so post-race time penalties are not included.
        Arrows compare with the previous lap. Data: OpenF1.
      </p>
    </div>
  )
}
