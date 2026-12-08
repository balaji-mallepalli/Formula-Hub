// The five picks of the predictions game, in form order
export const SLOTS = [
  { key: 'p1', label: 'Winner', short: 'P1' },
  { key: 'p2', label: 'Second', short: 'P2' },
  { key: 'p3', label: 'Third', short: 'P3' },
  { key: 'pole', label: 'Pole position', short: 'Pole' },
  { key: 'fastest_lap', label: 'Fastest lap', short: 'FL' },
]
export const PODIUM = ['p1', 'p2', 'p3']
export const MAX_POINTS = 45 // 3 × 10 + 5 exact-podium bonus + 5 pole + 5 fastest lap

/** Why these picks can't be saved yet, or null when they're complete. */
export function pickProblem(picks) {
  const missing = SLOTS.find((s) => !picks[s.key])
  if (missing) return `Pick a driver for ${missing.label.toLowerCase()}.`
  if (new Set(PODIUM.map((k) => picks[k])).size < 3) return 'Pick three different drivers for the podium.'
  return null
}

/** Full points for a pick: shown in purple, like a best time on the timing screens. */
export const isExact = (slot, points) => points === (slot === 'pole' || slot === 'fastest_lap' ? 5 : 10)
