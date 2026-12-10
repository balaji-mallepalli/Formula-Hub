// Helpers for the race events timeline (events come from /api/events, see
// backend/app/race_events.py): each is {lap, date, group, kind, text, cars}.

export const FILTERS = [
  { id: 'key', label: 'Key moments', groups: ['race', 'stewards', 'warning', 'retirement'] },
  { id: 'stewards', label: 'Stewards', groups: ['stewards', 'warning'] },
  { id: 'pit', label: 'Pit stops', groups: ['pit'] },
  { id: 'track_limits', label: 'Track limits', groups: ['track_limits'] },
  { id: 'all', label: 'Everything', groups: null },
]

/** The events a filter shows, optionally only those naming one car (number as a string). */
export function filterEvents(events, filterId, car = '') {
  const groups = FILTERS.find((f) => f.id === filterId)?.groups
  return events.filter(
    (e) => (!groups || groups.includes(e.group)) && (!car || e.cars.map(String).includes(car)),
  )
}

/** [{lap, events}] in lap order (events are already sorted by the backend). */
export function byLap(events) {
  const laps = []
  for (const e of events) {
    if (laps.at(-1)?.lap !== e.lap) laps.push({ lap: e.lap, events: [] })
    laps.at(-1).events.push(e)
  }
  return laps
}

// Colour carries meaning only: yellow for the Safety Car / VSC, red for a red flag and penalties
const YELLOW = new Set(['sc', 'sc_end', 'vsc', 'vsc_end'])
const RED = new Set(['red_flag', 'penalty', 'disqualified'])
export const tone = (kind) => (YELLOW.has(kind) ? 'yellow' : RED.has(kind) ? 'red' : 'neutral')

/** "LAW: lap 5 time deleted…" -> "Lap 5 time deleted…" when LAW is already shown beside it. */
export function withoutLeadingCode(text, codes) {
  const m = /^([A-Z]{3}): (.*)$/.exec(text)
  return m && codes.includes(m[1]) ? m[2][0].toUpperCase() + m[2].slice(1) : text
}

/** Penalties, reprimands and post-race investigations, each marked with the lap it was served on. */
export function stewardsNotes(events) {
  const served = events.filter((e) => e.kind === 'penalty_served')
  return events
    .filter((e) => ['penalty', 'reprimand', 'after_race', 'disqualified'].includes(e.kind))
    .map((e) => ({
      ...e,
      servedLap:
        e.kind === 'penalty'
          ? served.find((s) => s.lap >= e.lap && s.cars.some((c) => e.cars.includes(c)))?.lap ?? null
          : null,
    }))
}
