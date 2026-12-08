import { describe, expect, it } from 'vitest'
import { errorMessage } from './api'

describe('errorMessage', () => {
  it('passes plain messages through', () => {
    expect(errorMessage('Wrong email or password.', 401)).toBe('Wrong email or password.')
  })

  it('shows the first validation problem as a sentence', () => {
    const detail = [{ loc: ['body', 'email'], msg: 'value is not a valid email address: The domain is reserved' }]
    expect(errorMessage(detail, 422)).toBe('Value is not a valid email address: The domain is reserved.')
    expect(errorMessage([{ msg: 'Value error, Pick three drivers.' }], 422)).toBe('Pick three drivers.')
  })

  it('falls back to the status code', () => {
    expect(errorMessage(undefined, 500)).toBe('Request failed (500)')
    expect(errorMessage([], 422)).toBe('Request failed (422)')
  })
})
