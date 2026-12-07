import { useEffect, useMemo, useState } from 'react'
import { teamColor } from '../utils/teams'

// Race time (seconds since the start) shown on the map. While playing it glides
// from the previous lap's moment to this one, so cars drive round instead of jumping.
function useRaceClock(target, from, durationMs) {
  const [time, setTime] = useState(target)
  useEffect(() => {
    let frame
    const begin = from ?? target
    const started = performance.now()
    const tick = (now) => {
      const p = from == null ? 1 : Math.min(1, (now - started) / durationMs)
      setTime(begin + (target - begin) * p)
      if (p < 1) frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [target, from, durationMs])
  return time
}

// Index of the last value in a sorted array that is <= value
function floorIndex(sorted, value) {
  let lo = 0
  let hi = sorted.length - 1
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1
    if (sorted[mid] <= value) lo = mid
    else hi = mid - 1
  }
  return lo
}

// Where a car is at race time `t`: how far through its current lap it is (by time),
// placed at the same fraction of the reference lap
function carPosition(times, t, track) {
  if (!times || t < times[0] || t > times[times.length - 1]) return null
  const lap = Math.min(floorIndex(times, t), times.length - 2)
  const fraction = (t - times[lap]) / (times[lap + 1] - times[lap])
  const f = track.fraction
  const i = Math.min(floorIndex(f, fraction), f.length - 2)
  const k = f[i + 1] > f[i] ? (fraction - f[i]) / (f[i + 1] - f[i]) : 0
  const ys = track.y
  return [
    track.x[i] + (track.x[i + 1] - track.x[i]) * k,
    -(ys[i] + (ys[i + 1] - ys[i]) * k), // OpenF1's y axis points up; SVG's points down
  ]
}

export default function ReplayTrackMap({ data, frameTime, fromTime, durationMs, order, focus, onFocus }) {
  const { track, timelines, drivers } = data
  const time = useRaceClock(frameTime, fromTime, durationMs)

  const outline = useMemo(() => {
    const xs = track.x
    const ys = track.y.map((v) => -v)
    const [minX, maxX, minY, maxY] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)]
    const size = Math.max(maxX - minX, maxY - minY)
    const pad = size * 0.08
    return {
      size,
      viewBox: `${minX - pad} ${minY - pad} ${maxX - minX + 2 * pad} ${maxY - minY + 2 * pad}`,
      path: xs.map((x, i) => `${i ? 'L' : 'M'}${x},${ys[i]}`).join('') + 'Z',
      start: [xs[0], ys[0]],
    }
  }, [track])

  const r = outline.size * 0.016
  // Draw from last to first, so the leader is on top when cars bunch up
  const cars = order
    .filter((row) => !row.out)
    .map((row, i) => ({ number: row.number, position: i + 1, at: carPosition(timelines[row.number], time, track) }))
    .filter((c) => c.at)
    .reverse()
  // The highlighted car goes on top of everything
  cars.sort((a, b) => (a.number === focus) - (b.number === focus))

  return (
    <svg viewBox={outline.viewBox} className="mx-auto block max-h-80 w-full lg:max-h-[28rem]" role="img" aria-label="Track map with every car's position">
      <path d={outline.path} fill="none" className="stroke-f1-line" strokeWidth={14} strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
      <path d={outline.path} fill="none" className="stroke-gray-600" strokeWidth={2} strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
      <rect
        x={outline.start[0] - r * 0.3}
        y={outline.start[1] - r * 1.4}
        width={r * 0.6}
        height={r * 2.8}
        className="fill-white"
      >
        <title>Start / finish line</title>
      </rect>
      {cars.map((c) => {
        const d = drivers[c.number]
        const big = c.number === focus
        return (
          <g
            key={c.number}
            transform={`translate(${c.at[0]},${c.at[1]})`}
            onPointerEnter={() => onFocus(c.number)}
            onPointerLeave={() => onFocus(null)}
            className="cursor-default"
          >
            <title>{`P${c.position} ${d.name}`}</title>
            <circle r={big ? r * 1.5 : r} fill={teamColor(d.team.id)} className="stroke-f1-dark" strokeWidth={r * 0.35} />
            <text
              x={r * 1.6}
              y={0}
              dy="0.35em"
              fontSize={big ? r * 2.6 : r * 2}
              className={`font-semibold ${big ? 'fill-white' : 'fill-gray-300'}`}
              // Dark outline round the letters so they stay readable over the track
              stroke="#15151e"
              strokeWidth={r * 0.5}
              paintOrder="stroke"
            >
              {d.code}
            </text>
          </g>
        )
      })}
    </svg>
  )
}
