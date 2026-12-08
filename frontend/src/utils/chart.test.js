import { describe, expect, it } from 'vitest'
import { niceTicks, spreadLabels } from './chart'

describe('spreadLabels', () => {
  it('leaves labels that are far enough apart where they are', () => {
    expect(spreadLabels([10, 50, 100], 12)).toEqual([10, 50, 100])
  })

  it('pushes overlapping labels apart, keeping their order', () => {
    const out = spreadLabels([100, 95, 104], 12)
    const sorted = [...out].sort((a, b) => a - b)
    expect(sorted[1] - sorted[0]).toBeGreaterThanOrEqual(12)
    expect(sorted[2] - sorted[1]).toBeGreaterThanOrEqual(12)
    expect(out[1]).toBeLessThan(out[0]) // 95 was above 100, and stays above
    expect(out[0]).toBeLessThan(out[2])
  })

  it('pushes labels back up from the bottom edge', () => {
    const out = spreadLabels([196, 198, 200], 10, 0, 200)
    expect(Math.max(...out)).toBeLessThanOrEqual(200)
    expect(out).toEqual([180, 190, 200])
  })

  it('handles no labels and one label', () => {
    expect(spreadLabels([], 10)).toEqual([])
    expect(spreadLabels([5], 10, 0, 100)).toEqual([5])
  })
})

describe('niceTicks', () => {
  it('uses round steps that reach past the maximum', () => {
    expect(niceTicks(442)).toEqual([0, 200, 400, 600])
    expect(niceTicks(100)).toEqual([0, 25, 50, 75, 100])
    expect(niceTicks(0)).toEqual([0])
  })
})
