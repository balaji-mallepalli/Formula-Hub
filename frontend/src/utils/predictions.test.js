import { describe, expect, it } from 'vitest'
import { isExact, pickProblem } from './predictions'

const full = { p1: 'antonelli', p2: 'max_verstappen', p3: 'russell', pole: 'antonelli', fastest_lap: 'norris' }

describe('pickProblem', () => {
  it('accepts five picks with three different podium drivers', () => {
    expect(pickProblem(full)).toBeNull()
  })

  it('names the first missing pick', () => {
    expect(pickProblem({ ...full, p3: '' })).toBe('Pick a driver for third.')
    expect(pickProblem({})).toBe('Pick a driver for winner.')
  })

  it('refuses the same driver twice on the podium', () => {
    expect(pickProblem({ ...full, p2: 'antonelli' })).toMatch(/three different/)
  })

  it('lets the pole and fastest lap repeat a podium pick', () => {
    expect(pickProblem({ ...full, pole: 'max_verstappen', fastest_lap: 'max_verstappen' })).toBeNull()
  })
})

it('knows full points per pick', () => {
  expect(isExact('p1', 10)).toBe(true)
  expect(isExact('p2', 5)).toBe(false)
  expect(isExact('pole', 5)).toBe(true)
})
