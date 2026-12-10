import { describe, expect, it } from 'vitest'
import { byLap, filterEvents, stewardsNotes, tone, withoutLeadingCode } from './raceEvents'

const ev = (lap, group, kind, cars = [], text = kind) => ({ lap, group, kind, cars, text, date: null })

const EVENTS = [
  ev(2, 'race', 'vsc'),
  ev(7, 'stewards', 'penalty', [10]),
  ev(9, 'track_limits', 'deleted', [3]),
  ev(14, 'pit', 'pit', [3]),
  ev(21, 'stewards', 'penalty_served', [10]),
  ev(24, 'retirement', 'retired', [77]),
  ev(58, 'stewards', 'after_race', [1]),
]

describe('race events', () => {
  it('filters by group and by car', () => {
    expect(filterEvents(EVENTS, 'key').map((e) => e.lap)).toEqual([2, 7, 21, 24, 58])
    expect(filterEvents(EVENTS, 'pit').map((e) => e.lap)).toEqual([14])
    expect(filterEvents(EVENTS, 'all', '3').map((e) => e.lap)).toEqual([9, 14])
  })

  it('groups events by lap', () => {
    const laps = byLap([ev(7, 'stewards', 'penalty'), ev(7, 'race', 'sc'), ev(9, 'race', 'sc_end')])
    expect(laps.map((l) => [l.lap, l.events.length])).toEqual([
      [7, 2],
      [9, 1],
    ])
  })

  it('colours only the Safety Car, red flags and penalties', () => {
    expect(tone('vsc')).toBe('yellow')
    expect(tone('penalty')).toBe('red')
    expect(tone('pit')).toBe('neutral')
  })

  it('drops a driver code that is already shown', () => {
    expect(withoutLeadingCode('LAW: lap 5 time deleted', ['LAW'])).toBe('Lap 5 time deleted')
    expect(withoutLeadingCode('VSC deployed', [])).toBe('VSC deployed')
  })

  it('lists penalties with the lap they were served on', () => {
    const notes = stewardsNotes(EVENTS)
    expect(notes.map((n) => [n.lap, n.kind, n.servedLap])).toEqual([
      [7, 'penalty', 21],
      [58, 'after_race', null],
    ])
  })
})
