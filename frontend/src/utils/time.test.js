import { describe, expect, it } from 'vitest'
import { formatDay, formatLapTime, timeLeft } from './time'

describe('formatLapTime', () => {
  it('formats laps over a minute as m:ss.sss', () => {
    expect(formatLapTime(81.695)).toBe('1:21.695')
    expect(formatLapTime(60.05)).toBe('1:00.050')
  })

  it('leaves out the minutes under a minute', () => {
    expect(formatLapTime(17.171)).toBe('17.171')
    expect(formatLapTime(5.5)).toBe('05.500')
  })

  it('never shows 60 seconds when rounding up', () => {
    expect(formatLapTime(59.9996)).toBe('1:00.000')
    expect(formatLapTime(119.9999)).toBe('2:00.000')
  })
})

describe('formatDay', () => {
  it('keeps the calendar day of a race date in any time zone', () => {
    // "2026-12-06" is midnight UTC; in a time zone west of Greenwich a naive
    // format would show 5 Dec
    const text = formatDay('2026-12-06')
    expect(text).toMatch(/\b6\b/)
    expect(text).not.toMatch(/\b5\b/)
    expect(text).toContain('2026')
  })
})

describe('timeLeft', () => {
  it('is done for times in the past', () => {
    expect(timeLeft('2000-01-01T00:00:00Z')).toEqual({ done: true, d: 0, h: 0, m: 0, s: 0 })
  })

  it('splits the time left into days, hours, minutes and seconds', () => {
    const soon = new Date(Date.now() + ((2 * 24 + 3) * 3600 + 4 * 60 + 5) * 1000 + 500).toISOString()
    expect(timeLeft(soon)).toMatchObject({ done: false, d: 2, h: 3, m: 4, s: 5 })
  })
})
