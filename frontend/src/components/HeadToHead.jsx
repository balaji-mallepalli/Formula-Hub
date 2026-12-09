import { Link } from 'react-router-dom'
import { formatPoints } from '../utils/results'

/** One comparison as a split bar: this driver's share in their team colour on the left,
 *  the team-mate's on the right. */
function Split({ label, mine, theirs, color, format = String }) {
  const total = mine + theirs
  const share = total ? (mine / total) * 100 : 50
  return (
    <div>
      <div className="flex items-baseline justify-between text-sm">
        <span className="w-12 font-semibold tabular-nums">{format(mine)}</span>
        <span className="text-xs text-gray-400">{label}</span>
        <span className="w-12 text-right tabular-nums text-gray-300">{format(theirs)}</span>
      </div>
      <div className="mt-1.5 flex h-1.5 gap-0.5" aria-hidden="true">
        <div className="rounded-l-sm" style={{ width: `${share}%`, background: color }} />
        <div className="flex-1 rounded-r-sm bg-white/20" />
      </div>
    </div>
  )
}

/** A driver against one team-mate over the weekends they shared:
 *  qualifying, race (a retirement counts as behind) and points. */
export default function HeadToHead({ driver, h2h, color }) {
  const { teammate } = h2h
  return (
    <section className="rounded-lg border border-f1-line bg-f1-panel p-4">
      <div className="flex items-baseline justify-between gap-3">
        <h3 className="font-semibold">
          {driver.code} <span className="font-normal text-gray-400">vs</span>{' '}
          <Link to={`/drivers/${teammate.id}`} className="hover:underline">
            {teammate.name}
          </Link>
        </h3>
        <span className="shrink-0 text-xs text-gray-400">
          {h2h.weekends} {h2h.weekends === 1 ? 'weekend' : 'weekends'}
        </span>
      </div>
      <div className="mt-4 space-y-4">
        <Split label="Qualifying" mine={h2h.qualifying[0]} theirs={h2h.qualifying[1]} color={color} />
        <Split label="Race" mine={h2h.race[0]} theirs={h2h.race[1]} color={color} />
        <Split label="Points" mine={h2h.points[0]} theirs={h2h.points[1]} color={color} format={formatPoints} />
      </div>
    </section>
  )
}
