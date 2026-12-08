import { expect, it } from 'vitest'
import { compound } from './tyres'

it('has a colour and letter for every compound', () => {
  for (const [name, letter] of [['SOFT', 'S'], ['MEDIUM', 'M'], ['HARD', 'H'], ['INTERMEDIATE', 'I'], ['WET', 'W']]) {
    expect(compound(name).letter).toBe(letter)
    expect(compound(name).color).toMatch(/^#[0-9a-f]{6}$/)
  }
})

it('falls back to "unknown" for missing or odd compound names', () => {
  for (const name of [undefined, null, 'UNKNOWN', 'TEST_UNKNOWN']) {
    expect(compound(name).letter).toBe('?')
  }
})
