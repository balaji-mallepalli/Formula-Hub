import { teamColor } from '../utils/teams'

// Official-style Pirelli compound colours
const COMPOUNDS = {
  SOFT: { color: '#ff3333', letter: 'S', text: 'text-white' },
  MEDIUM: { color: '#ffd12e', letter: 'M', text: 'text-black' },
  HARD: { color: '#f0f0ec', letter: 'H', text: 'text-black' },
  INTERMEDIATE: { color: '#39b54a', letter: 'I', text: 'text-white' },
  WET: { color: '#0090d0', letter: 'W', text: 'text-white' },
  UNKNOWN: { color: '#6b6b7b', letter: '?', text: 'text-white' },
}
const compound = (name) => COMPOUNDS[name] ?? COMPOUNDS.UNKNOWN

function Legend() {
  return (
    <div className="mb-4 flex flex-wrap items-center gap-4 text-xs font-semibold uppercase tracking-wider text-gray-400">
      {['SOFT', 'MEDIUM', 'HARD', 'INTERMEDIATE', 'WET'].map((name) => (
        <span key={name} className="flex items-center gap-1.5">
          <span className="h-3 w-3 rounded-full" style={{ background: compound(name).color }} />
          {name.toLowerCase()}
        </span>
      ))}
      <span className="flex items-center gap-1.5">
        <span className="used-tyre h-3 w-5 rounded-sm bg-gray-300" /> used set
      </span>
    </div>
  )
}

function LapAxis({ total }) {
  const ticks = []
  for (let lap = 10; lap < total; lap += 10) ticks.push(lap)
  return (
    // Margins match the driver label (left) and pit-stop column (right) so ticks line up
    <div className="relative mt-1 ml-24 mr-10 h-5 text-[10px] text-gray-500 tabular-nums">
      <span className="absolute left-0">1</span>
      {ticks.map((lap) => (
        <span key={lap} className="absolute -translate-x-1/2" style={{ left: `${(lap / total) * 100}%` }}>
          {lap}
        </span>
      ))}
      <span className="absolute right-0">{total}</span>
    </div>
  )
}

function StintBar({ stint, total }) {
  const c = compound(stint.compound)
  const laps = stint.end - stint.start + 1
  const used = stint.tyre_age_at_start > 0
  const title =
    `${stint.compound.toLowerCase()} · laps ${stint.start}–${stint.end} (${laps} laps)` +
    (used ? ` · used set, ${stint.tyre_age_at_start} laps old at start` : ' · new set')
  return (
    <div
      title={title}
      className={`absolute top-0 flex h-full items-center justify-center overflow-hidden rounded-sm border-r-2 border-f1-dark text-[11px] font-black ${c.text} ${used ? 'used-tyre' : ''}`}
      style={{
        left: `${((stint.start - 1) / total) * 100}%`,
        width: `${(laps / total) * 100}%`,
        // backgroundColor, not background: the shorthand would erase the used-set stripes
        backgroundColor: c.color,
      }}
    >
      {/* Only label stints wide enough to fit a letter */}
      {laps / total > 0.04 && c.letter}
    </div>
  )
}

export default function StrategyChart({ data }) {
  const total = data.total_laps
  return (
    <div className="rounded-lg border border-f1-line bg-f1-panel p-4 md:p-6">
      <Legend />
      <div className="space-y-1.5">
        {data.drivers.map((d) => (
          <div key={d.driver.id} className="flex items-center gap-2">
            <div className="flex w-22 shrink-0 items-center gap-2 text-sm">
              <span className="w-6 text-right font-black tabular-nums text-gray-400">{d.position}</span>
              <span className="h-4 w-1 rounded" style={{ background: teamColor(d.team.id) }} />
              <span className="font-bold" title={`${d.driver.name} · ${d.team.name}`}>
                {d.driver.code}
              </span>
            </div>
            <div className="relative h-6 flex-1 rounded-sm bg-f1-dark">
              {d.stints.length === 0 ? (
                <span className="absolute inset-0 flex items-center px-2 text-xs text-gray-500">
                  No tyre data
                </span>
              ) : (
                d.stints.map((s, i) => <StintBar key={i} stint={s} total={total} />)
              )}
              {/* Retired cars: mark where the race ended for them */}
              {d.laps < total && (
                <span
                  className="absolute top-0 flex h-full items-center pl-1.5 text-[10px] font-bold uppercase text-gray-500"
                  style={{ left: `${(d.laps / total) * 100}%` }}
                >
                  {d.status === 'Lapped' ? '' : d.status}
                </span>
              )}
            </div>
            <span className="w-8 shrink-0 text-right text-xs tabular-nums text-gray-500" title="Pit stops">
              {d.pit_stops.length}×
            </span>
          </div>
        ))}
      </div>
      <LapAxis total={total} />
      <p className="mt-3 text-xs text-gray-500">
        Hover a stint for its laps and tyre age. Right column: number of pit stops. Data: OpenF1.
      </p>
    </div>
  )
}
