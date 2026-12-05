import Countdown from './Countdown'
import { formatLocal, isPast } from '../utils/time'

export default function NextRaceCard({ race }) {
  const { next_session: next } = race

  return (
    <section className="overflow-hidden rounded-xl border border-f1-line bg-f1-panel">
      <div className="border-l-8 border-f1-red p-6 md:p-8">
        <p className="text-sm font-semibold uppercase tracking-widest text-f1-red">
          Round {race.round} · {race.season}
        </p>
        <h1 className="mt-1 text-4xl font-black uppercase italic md:text-5xl">{race.name}</h1>
        <p className="mt-1 text-gray-400">
          {race.circuit} · {race.locality}, {race.country}
        </p>

        <div className="mt-8 grid gap-8 md:grid-cols-2">
          <div>
            <p className="mb-3 text-sm font-semibold uppercase tracking-widest text-gray-400">
              {next.name} starts in
            </p>
            <Countdown target={next.start} />
          </div>

          <div>
            <p className="mb-3 text-sm font-semibold uppercase tracking-widest text-gray-400">
              Weekend schedule (your time)
            </p>
            <ul className="divide-y divide-f1-line">
              {race.sessions.map((s) => {
                const isNext = s.start === next.start
                const done = isPast(s.start) && !isNext
                return (
                  <li
                    key={s.name}
                    className={`flex justify-between py-2 ${done ? 'text-gray-600 line-through' : ''}`}
                  >
                    <span className={`font-semibold ${isNext ? 'text-f1-red' : ''}`}>
                      {s.name}
                    </span>
                    <span className="tabular-nums">{formatLocal(s.start)}</span>
                  </li>
                )
              })}
            </ul>
          </div>
        </div>
      </div>
    </section>
  )
}
