/** A row of career or season figures: a large number over a small label, with an
 *  optional note (like the years of a driver's titles). null shows as "–". */
export default function StatList({ stats }) {
  return (
    // Phones: rows of three, or two for four figures so no row has one left over
    <dl
      className={`grid gap-x-4 gap-y-5 sm:flex sm:flex-wrap sm:gap-x-10 ${
        stats.length === 4 ? 'grid-cols-2' : 'grid-cols-3'
      }`}
    >
      {stats.map((s) => (
        // The label comes first for screen readers; the number is shown above it
        <div key={s.label} className="flex min-w-0 flex-col">
          <dt className="order-2 mt-1.5 text-xs text-gray-400">{s.label}</dt>
          <dd className="order-1 text-3xl leading-none font-bold tabular-nums">{s.value ?? '–'}</dd>
          {s.note && <dd className="order-3 mt-0.5 text-xs text-gray-500">{s.note}</dd>}
        </div>
      ))}
    </dl>
  )
}
