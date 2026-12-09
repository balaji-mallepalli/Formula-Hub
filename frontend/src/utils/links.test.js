import { describe, expect, it } from 'vitest'
import { driverPath, teamPath } from './links'
import { CURRENT_YEAR } from './time'

describe('driver and team links', () => {
  it('leaves out this season, the pages open on it anyway', () => {
    expect(driverPath('alonso', CURRENT_YEAR)).toBe('/drivers/alonso')
    expect(teamPath('ferrari')).toBe('/teams/ferrari')
  })

  it('keeps a past season', () => {
    expect(driverPath('alonso', 2012)).toBe('/drivers/alonso?season=2012')
    expect(teamPath('red_bull', '2021')).toBe('/teams/red_bull?season=2021')
  })
})
