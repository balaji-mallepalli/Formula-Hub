import { useEffect, useState } from 'react'
import { timeLeft } from '../utils/time'

const pad = (n) => String(n).padStart(2, '0')

export default function Countdown({ target }) {
  // A clock tick forces a re-render every second; the time left is derived from it.
  const [, setTick] = useState(0)
  const left = timeLeft(target)

  useEffect(() => {
    const id = setInterval(() => setTick((t) => t + 1), 1000)
    return () => clearInterval(id) // stop ticking when the component goes away
  }, [])

  if (left.done) {
    return (
      <div className="inline-flex items-center gap-2 rounded-lg bg-f1-red px-4 py-2 text-lg font-semibold">
        <span className="h-3 w-3 animate-pulse rounded-full bg-white" /> Under way
      </div>
    )
  }

  const parts = [
    ['days', left.d],
    ['hours', left.h],
    ['minutes', left.m],
    ['seconds', left.s],
  ]

  return (
    <div className="flex gap-3">
      {parts.map(([label, value]) => (
        <div
          key={label}
          className="w-20 rounded-lg border border-f1-line bg-f1-dark py-3 text-center"
        >
          <div className="text-4xl font-semibold tabular-nums">{pad(value)}</div>
          <div className="text-xs text-gray-400">{label}</div>
        </div>
      ))}
    </div>
  )
}
