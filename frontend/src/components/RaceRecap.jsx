import { getRecap } from '../api'
import { useKeyedFetch } from '../utils/useKeyedFetch'

/** A short AI-written summary of the race, above the classification. It loads on its
 *  own and disappears on any error (AI busy, daily limit), so the table never waits. */
export default function RaceRecap({ year, round }) {
  const recap = useKeyedFetch(`${year}/${round}`, () => getRecap(year, round))
  if (recap.error) return null

  return (
    <section className="mb-4 rounded-lg border border-f1-line bg-f1-panel p-4 md:p-6" aria-busy={!!recap.loading}>
      <h2 className="font-semibold">Race recap</h2>
      {recap.loading ? (
        <p className="mt-3 animate-pulse text-gray-400">Writing the recap…</p>
      ) : (
        <>
          <div className="mt-3 max-w-3xl space-y-3 leading-relaxed text-gray-200">
            {recap.data.text
              .split(/\n\s*\n/)
              .filter(Boolean)
              .map((paragraph, i) => (
                <p key={i}>{paragraph.trim()}</p>
              ))}
          </div>
          <p className="mt-4 text-xs text-gray-500">Written by AI from the race data. It can make mistakes.</p>
        </>
      )}
    </section>
  )
}
