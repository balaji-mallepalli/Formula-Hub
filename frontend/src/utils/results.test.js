import { describe, expect, it } from 'vitest'
import { ageOn, finishLabel, formatPoints, isClassified, ordinal } from './results'

describe('results helpers', () => {
  it('names unclassified finishes', () => {
    expect(finishLabel('4')).toBe('4')
    expect(finishLabel('R')).toBe('DNF')
    expect(finishLabel('D')).toBe('DSQ')
    expect(finishLabel(null)).toBe('–')
    expect(isClassified('12')).toBe(true)
    expect(isClassified('R')).toBe(false)
  })

  it('writes ordinals', () => {
    expect([1, 2, 3, 4, 11, 12, 13, 21, 22, 103].map(ordinal)).toEqual([
      '1st', '2nd', '3rd', '4th', '11th', '12th', '13th', '21st', '22nd', '103rd',
    ])
  })

  it('leaves a position that is not a number as it is', () => {
    expect(ordinal('-')).toBe('-')
    expect(ordinal('D')).toBe('D')
  })

  it('drops a needless decimal from points', () => {
    expect(formatPoints(25)).toBe('25')
    expect(formatPoints(7.5)).toBe('7.5')
    expect(formatPoints(null)).toBe('–')
  })

  it('counts age from the date of birth', () => {
    expect(ageOn('1981-07-29', new Date(2026, 6, 28))).toBe(44)
    expect(ageOn('1981-07-29', new Date(2026, 6, 29))).toBe(45)
  })
})
