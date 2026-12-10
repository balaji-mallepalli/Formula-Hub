import { describe, expect, it } from 'vitest'
import { clashes, colorDistance, pairColors } from './colors'
import { teamColor } from './teams'

describe('colorDistance', () => {
  it('is 0 for the same colour', () => {
    expect(colorDistance('#27f4d2', '#27f4d2')).toBe(0)
  })

  it('is about 100 between black and white', () => {
    expect(colorDistance('#000000', '#ffffff')).toBeCloseTo(100, 0)
  })

  it('is symmetric', () => {
    expect(colorDistance('#e8002d', '#3671c6')).toBeCloseTo(colorDistance('#3671c6', '#e8002d'), 10)
  })
})

describe('clashes', () => {
  it('flags the 2026 colours that look alike', () => {
    expect(clashes(teamColor('audi'), [teamColor('ferrari')])).toBe(true)
    expect(clashes(teamColor('cadillac'), [teamColor('haas')])).toBe(true)
  })

  it('leaves clearly different colours alone', () => {
    expect(clashes(teamColor('mclaren'), [teamColor('ferrari'), teamColor('mercedes')])).toBe(false)
    expect(clashes(teamColor('ferrari'), [])).toBe(false)
  })
})

describe('pairColors', () => {
  it('keeps both team colours when they are easy to tell apart', () => {
    expect(pairColors('mercedes', 'red_bull')).toEqual([teamColor('mercedes'), teamColor('red_bull')])
  })

  it('gives driver B a contrasting colour when both drive for the same team', () => {
    const [a, b] = pairColors('mercedes', 'mercedes')
    expect(a).toBe(teamColor('mercedes'))
    expect(b).not.toBe(a)
    expect(colorDistance(a, b)).toBeGreaterThanOrEqual(20)
  })

  it('also separates two similar reds from different teams', () => {
    expect(colorDistance(teamColor('ferrari'), teamColor('audi'))).toBeLessThan(20)
    const [a, b] = pairColors('ferrari', 'audi')
    expect(colorDistance(a, b)).toBeGreaterThanOrEqual(20)
  })

  it('handles teams it has no colour for', () => {
    const [a, b] = pairColors('unknown_team', 'another_unknown')
    expect(colorDistance(a, b)).toBeGreaterThanOrEqual(20)
  })
})
