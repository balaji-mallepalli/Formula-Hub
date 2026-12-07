import { useEffect, useId, useRef, useState } from 'react'
import { pairColors } from '../utils/colors'
import { formatLapTime } from '../utils/time'

const GUTTER = 52 // px left of the plots, for the y-axis labels
const RIGHT = 12
const DASH = '6 3' // driver B is dashed, so the two never rely on colour alone

// Width of an element, kept up to date when the window resizes
function useWidth() {
  const ref = useRef(null)
  const [width, setWidth] = useState(0)
  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width))
    observer.observe(ref.current)
    return () => observer.disconnect()
  }, [])
  return [ref, width]
}

// Index of the value in a sorted array closest to `value`
function nearest(sorted, value) {
  let lo = 0
  let hi = sorted.length - 1
  while (lo < hi) {
    const mid = (lo + hi) >> 1
    if (sorted[mid] < value) lo = mid + 1
    else hi = mid
  }
  return lo > 0 && value - sorted[lo - 1] < sorted[lo] - value ? lo - 1 : lo
}

function linePath(xs, ys, x, y, step) {
  return xs
    .map((d, i) => {
      if (i === 0) return `M${x(d)},${y(ys[i])}`
      // Gear changes are instant: draw steps, not slopes
      return step ? `H${x(d)}V${y(ys[i])}` : `L${x(d)},${y(ys[i])}`
    })
    .join('')
}

function PanelTitle({ children }) {
  return (
    <text x={GUTTER} y={11} className="fill-gray-400 text-[10px] font-semibold uppercase tracking-widest">
      {children}
    </text>
  )
}

function YTick({ y, width, label }) {
  return (
    <g>
      <line x1={GUTTER} x2={width - RIGHT} y1={y} y2={y} className="stroke-f1-line" />
      <text x={GUTTER - 8} y={y} dy="0.32em" textAnchor="end" className="fill-gray-500 text-[10px] tabular-nums">
        {label}
      </text>
    </g>
  )
}

function LinePanel({ title, height, domain, ticks, channel, drivers, colors, x, width, step }) {
  const top = 20
  const bottom = 6
  const y = (v) => top + (1 - (v - domain[0]) / (domain[1] - domain[0])) * (height - top - bottom)
  return (
    <svg width={width} height={height} className="block">
      <PanelTitle>{title}</PanelTitle>
      {ticks.map((t) => (
        <YTick key={t} y={y(t)} width={width} label={t} />
      ))}
      {drivers.map((d, i) => (
        <path
          key={d.number}
          d={linePath(d.trace.distance, d.trace[channel], x, y, step)}
          fill="none"
          stroke={colors[i]}
          strokeWidth={2}
          strokeDasharray={i ? DASH : undefined}
          strokeLinejoin="round"
        />
      ))}
    </svg>
  )
}

// Gap between the drivers along the lap. Shaded in the colour of whoever is ahead.
function DeltaPanel({ delta, drivers, colors, x, width, height }) {
  const clip = useId()
  const top = 20
  const bottom = 8
  const max = Math.max(...delta.seconds.map(Math.abs), 0.05)
  const limit = [0.05, 0.1, 0.2, 0.25, 0.5, 1, 2, 5, 10].find((v) => v >= max) ?? Math.ceil(max)
  const y = (v) => top + (1 - (v + limit) / (2 * limit)) * (height - top - bottom)
  const line = linePath(delta.distance, delta.seconds, x, y)
  const last = delta.distance[delta.distance.length - 1]
  const area = `${line}L${x(last)},${y(0)}L${x(0)},${y(0)}Z`
  return (
    <svg width={width} height={height} className="block">
      <defs>
        <clipPath id={`${clip}-up`}>
          <rect x={0} y={0} width={width} height={y(0)} />
        </clipPath>
        <clipPath id={`${clip}-down`}>
          <rect x={0} y={y(0)} width={width} height={height} />
        </clipPath>
      </defs>
      <PanelTitle>Gap (s)</PanelTitle>
      <YTick y={y(limit)} width={width} label={limit} />
      <YTick y={y(-limit)} width={width} label={limit} />
      <line x1={GUTTER} x2={width - RIGHT} y1={y(0)} y2={y(0)} className="stroke-gray-500" />
      <text x={GUTTER - 8} y={y(0)} dy="0.32em" textAnchor="end" className="fill-gray-500 text-[10px]">
        0
      </text>
      {/* Above the zero line = driver A ahead, below = driver B ahead */}
      <path d={area} fill={colors[0]} fillOpacity={0.3} clipPath={`url(#${clip}-up)`} />
      <path d={area} fill={colors[1]} fillOpacity={0.3} clipPath={`url(#${clip}-down)`} />
      <path d={line} fill="none" stroke="#e5e5ea" strokeWidth={2} strokeLinejoin="round" />
      <text x={width - RIGHT - 4} y={top + 10} textAnchor="end" className="fill-gray-400 text-[10px]">
        ▲ {drivers[0].code} ahead
      </text>
      <text x={width - RIGHT - 4} y={height - bottom - 4} textAnchor="end" className="fill-gray-400 text-[10px]">
        ▼ {drivers[1].code} ahead
      </text>
    </svg>
  )
}

// One row per driver, filled where the brake pedal is pressed
function BrakePanel({ drivers, colors, x, width }) {
  const rowH = 12
  return (
    <svg width={width} height={20 + drivers.length * (rowH + 4)} className="block">
      <PanelTitle>Brake</PanelTitle>
      {drivers.map((d, row) => {
        const { distance, brake } = d.trace
        const y = 20 + row * (rowH + 4)
        const spans = []
        brake.forEach((on, i) => {
          if (!on) return
          const end = distance[i + 1] ?? distance[i]
          const prev = spans[spans.length - 1]
          if (prev && prev.end === distance[i]) prev.end = end
          else spans.push({ start: distance[i], end })
        })
        return (
          <g key={d.number}>
            <text x={GUTTER - 8} y={y + rowH / 2} dy="0.32em" textAnchor="end" className="fill-gray-500 text-[10px]">
              {d.code}
            </text>
            <rect x={GUTTER} y={y} width={width - GUTTER - RIGHT} height={rowH} className="fill-f1-dark" />
            {spans.map((s) => (
              <rect
                key={s.start}
                x={x(s.start)}
                y={y}
                width={Math.max(1, x(s.end) - x(s.start))}
                height={rowH}
                fill={colors[row]}
              />
            ))}
          </g>
        )
      })}
    </svg>
  )
}

function DistanceAxis({ length, x, width }) {
  const ticks = []
  for (let d = 0; d <= length; d += 1000) ticks.push(d)
  return (
    <svg width={width} height={18} className="block">
      {ticks.map((d) => (
        <text key={d} x={x(d)} y={12} textAnchor="middle" className="fill-gray-500 text-[10px] tabular-nums">
          {d ? `${d / 1000} km` : '0'}
        </text>
      ))}
    </svg>
  )
}

function Tooltip({ data, colors, distance, left, flip }) {
  const delta = data.delta.seconds[Math.min(Math.round(distance / 10), data.delta.seconds.length - 1)]
  const ahead = delta >= 0 ? data.drivers[0] : data.drivers[1]
  return (
    <div
      className="pointer-events-none absolute top-6 z-10 w-52 rounded border border-f1-line bg-f1-dark/95 p-2.5 text-xs shadow-lg"
      style={flip ? { right: `calc(100% - ${left}px + 12px)` } : { left: left + 12 }}
    >
      <div className="mb-1.5 text-gray-400 tabular-nums">{Math.round(distance).toLocaleString()} m into the lap</div>
      {data.drivers.map((d, i) => {
        const at = nearest(d.trace.distance, distance)
        const t = d.trace
        return (
          <div key={d.number} className="flex items-center gap-2 py-0.5">
            <svg width={14} height={4}>
              <line x1={0} x2={14} y1={2} y2={2} stroke={colors[i]} strokeWidth={2} strokeDasharray={i ? '4 2' : undefined} />
            </svg>
            <span className="w-8 text-gray-400">{d.code}</span>
            <span className="font-bold text-white tabular-nums">{t.speed[at]}</span>
            <span className="text-gray-500">km/h</span>
            <span className="ml-auto text-gray-300 tabular-nums">
              {t.brake[at] ? 'BRAKE' : `${t.throttle[at]}%`} · G{t.gear[at]}
            </span>
          </div>
        )
      })}
      <div className="mt-1.5 border-t border-f1-line pt-1.5 text-gray-300">
        <span className="font-bold text-white tabular-nums">{Math.abs(delta).toFixed(3)} s</span>{' '}
        {Math.abs(delta) < 0.0005 ? 'level' : `${ahead.code} ahead`}
      </div>
    </div>
  )
}

function TrackMap({ data, colors, hover }) {
  const { track, mini_sectors: sectors, drivers } = data
  // OpenF1's y axis points up; SVG's points down
  const xs = track.x
  const ys = track.y.map((v) => -v)
  const [minX, maxX, minY, maxY] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)]
  const pad = Math.max(maxX - minX, maxY - minY) * 0.06
  const viewBox = `${minX - pad} ${minY - pad} ${maxX - minX + 2 * pad} ${maxY - minY + 2 * pad}`
  const dot = hover == null ? null : nearest(track.distance, hover)
  const wins = sectors.filter((s) => s.faster === 'a').length

  return (
    <div>
      <svg viewBox={viewBox} className="mx-auto block max-h-72 w-full" role="img" aria-label="Track map coloured by the faster driver in each mini-sector">
        {sectors.map((s) => {
          const idx = []
          track.distance.forEach((d, i) => {
            if (d >= s.start && d <= s.end) idx.push(i)
          })
          if (!idx.length) return null
          if (idx[0] > 0) idx.unshift(idx[0] - 1) // join up with the previous mini-sector
          if (idx[idx.length - 1] < xs.length - 1) idx.push(idx[idx.length - 1] + 1)
          const who = s.faster === 'a' ? 0 : 1
          return (
            <path
              key={s.start}
              d={idx.map((i, k) => `${k ? 'L' : 'M'}${xs[i]},${ys[i]}`).join('')}
              fill="none"
              stroke={colors[who]}
              strokeWidth={6}
              strokeLinecap="round"
              strokeLinejoin="round"
              vectorEffect="non-scaling-stroke"
            >
              <title>{`${drivers[who].code} faster here by ${s.gain.toFixed(3)} s (${s.start}–${s.end} m)`}</title>
            </path>
          )
        })}
        {/* Start / finish line */}
        {/* Dark ring so it stays visible on a white (fallback colour) segment */}
        <circle cx={xs[0]} cy={ys[0]} r={pad * 0.4} className="fill-white stroke-f1-dark" strokeWidth={pad * 0.15} />
        {dot != null && (
          <circle cx={xs[dot]} cy={ys[dot]} r={pad * 0.45} className="fill-white stroke-f1-dark" strokeWidth={pad * 0.15} />
        )}
      </svg>
      <div className="mt-3 flex flex-wrap justify-center gap-x-4 gap-y-1 text-xs text-gray-400">
        {drivers.map((d, i) => (
          <span key={d.number} className="flex items-center gap-1.5">
            <span className="h-2 w-4 rounded-sm" style={{ backgroundColor: colors[i] }} />
            <span className="font-bold text-white">{d.code}</span> faster in {i ? sectors.length - wins : wins}/
            {sectors.length}
          </span>
        ))}
        <span className="flex items-center gap-1.5">
          <span className="h-2 w-2 rounded-full bg-white" /> start / finish
        </span>
      </div>
    </div>
  )
}

function LapTable({ drivers, colors }) {
  const [a, b] = drivers
  const cells = [
    ['Lap time', (d) => d.lap_time, formatLapTime, 'low'],
    ['Sector 1', (d) => d.sectors[0], (v) => v.toFixed(3), 'low'],
    ['Sector 2', (d) => d.sectors[1], (v) => v.toFixed(3), 'low'],
    ['Sector 3', (d) => d.sectors[2], (v) => v.toFixed(3), 'low'],
    ['Speed trap', (d) => d.speed_trap, (v) => `${v} km/h`, 'high'],
  ]
  return (
    <table className="w-full text-sm">
      <thead className="text-xs uppercase tracking-widest text-gray-400">
        <tr>
          <th className="pb-2 text-left font-semibold" />
          {drivers.map((d, i) => (
            <th key={d.number} className="pb-2 text-right font-semibold">
              <span className="inline-flex items-center gap-1.5">
                <svg width={14} height={4}>
                  <line x1={0} x2={14} y1={2} y2={2} stroke={colors[i]} strokeWidth={2} strokeDasharray={i ? '4 2' : undefined} />
                </svg>
                <span className="text-white">{d.code}</span>
              </span>
              <div className="text-[10px] font-normal normal-case tracking-normal text-gray-500">lap {d.lap_number}</div>
            </th>
          ))}
          <th className="pb-2 text-right font-semibold">Gap</th>
        </tr>
      </thead>
      <tbody className="divide-y divide-f1-line">
        {cells.map(([label, get, format, better]) => {
          const [va, vb] = [get(a), get(b)]
          const known = va != null && vb != null
          const best = known && (better === 'low' ? Math.min(va, vb) : Math.max(va, vb))
          return (
            <tr key={label}>
              <td className="py-1.5 text-gray-400">{label}</td>
              {[va, vb].map((v, i) => (
                <td key={i} className={`py-1.5 text-right tabular-nums ${known && v === best ? 'font-bold text-white' : 'text-gray-400'}`}>
                  {v == null ? '–' : format(v)}
                </td>
              ))}
              <td className="py-1.5 text-right text-gray-400 tabular-nums">
                {/* Who was better, and by how much */}
                {known && va !== vb
                  ? `${(va === best ? a : b).code} by ${
                      better === 'low' ? Math.abs(vb - va).toFixed(3) : Math.abs(vb - va)
                    }`
                  : known
                    ? 'level'
                    : ''}
              </td>
            </tr>
          )
        })}
      </tbody>
    </table>
  )
}

export default function TelemetryCompare({ data }) {
  const { drivers, lap_length: length } = data
  const colors = pairColors(drivers[0].team.id, drivers[1].team.id)
  const [ref, width] = useWidth()
  const [hover, setHover] = useState(null) // distance (m) under the pointer
  const plotW = Math.max(0, width - GUTTER - RIGHT)
  const x = (d) => GUTTER + (d / length) * plotW
  const speeds = drivers.flatMap((d) => d.trace.speed)
  const speedDomain = [Math.floor(Math.min(...speeds) / 50) * 50, Math.ceil(Math.max(...speeds) / 50) * 50]
  const speedTicks = []
  for (let v = Math.ceil(speedDomain[0] / 100) * 100; v <= speedDomain[1]; v += 100) speedTicks.push(v)

  function pointerTo(clientX) {
    const box = ref.current.getBoundingClientRect()
    const d = ((clientX - box.left - GUTTER) / plotW) * length
    setHover(Math.min(length, Math.max(0, d)))
  }

  function onKeyDown(e) {
    const step = e.shiftKey ? 250 : 25
    if (e.key === 'ArrowRight') setHover((h) => Math.min(length, (h ?? -step) + step))
    else if (e.key === 'ArrowLeft') setHover((h) => Math.max(0, (h ?? length + step) - step))
    else return
    e.preventDefault()
  }

  const shared = { drivers, colors, x, width }
  return (
    <div className="space-y-4">
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="rounded-lg border border-f1-line bg-f1-panel p-4 md:p-5">
          <LapTable drivers={drivers} colors={colors} />
          <p className="mt-3 text-xs text-gray-500">
            Each driver&apos;s fastest lap of the session (deleted laps excluded). Faster value in bold.
          </p>
        </div>
        <div className="rounded-lg border border-f1-line bg-f1-panel p-4 md:p-5">
          <TrackMap data={data} colors={colors} hover={hover} />
        </div>
      </div>

      <div className="rounded-lg border border-f1-line bg-f1-panel p-3 md:p-5">
        <div
          ref={ref}
          tabIndex={0}
          aria-label="Telemetry charts. Use the left and right arrow keys to move along the lap."
          className="relative cursor-crosshair outline-none focus-visible:ring-1 focus-visible:ring-gray-500"
          onPointerMove={(e) => pointerTo(e.clientX)}
          onPointerDown={(e) => pointerTo(e.clientX)}
          onPointerLeave={(e) => e.pointerType === 'mouse' && setHover(null)}
          onKeyDown={onKeyDown}
          onBlur={() => setHover(null)}
        >
          {width > 0 && (
            <>
              <LinePanel title="Speed (km/h)" height={210} domain={speedDomain} ticks={speedTicks} channel="speed" {...shared} />
              <DeltaPanel delta={data.delta} height={110} {...shared} />
              <LinePanel title="Throttle (%)" height={80} domain={[0, 100]} ticks={[0, 100]} channel="throttle" {...shared} />
              <BrakePanel {...shared} />
              <LinePanel title="Gear" height={80} domain={[1, 8]} ticks={[2, 4, 6, 8]} channel="gear" step {...shared} />
              <DistanceAxis length={length} x={x} width={width} />
            </>
          )}
          {hover != null && (
            <>
              <div className="pointer-events-none absolute inset-y-0 w-px bg-white/50" style={{ left: x(hover) }} />
              <Tooltip data={data} colors={colors} distance={hover} left={x(hover)} flip={x(hover) > width / 2} />
            </>
          )}
        </div>
        <p className="mt-3 text-xs text-gray-500">
          Hover (or tap, or use ← →) to read both cars at any point of the lap. Distance is worked out from
          speed, so it can differ from the official lap length by about 1%. Telemetry: OpenF1, ~4 samples per
          second.
        </p>
      </div>
    </div>
  )
}
