import { describe, expect, it } from 'vitest'
import { initials, sized } from './headshots'
import { teamLogo } from './teams'

describe('driver photos and team logos', () => {
  it('makes initials from a name', () => {
    expect(initials('Max Verstappen')).toBe('MV')
    expect(initials('Andrea Kimi Antonelli')).toBe('AA')
    expect(initials('Zhou')).toBe('Z')
    expect(initials('')).toBe('')
  })

  it('asks formula1.com for a bigger photo when shown large', () => {
    const url = 'https://media.formula1.com/x/maxver01.png.transform/1col/image.png'
    expect(sized(url, 32)).toBe(url)
    expect(sized(url, 128)).toContain('/2col/')
  })

  it('knows the logo of current teams only', () => {
    expect(teamLogo('red_bull')).toContain('/2026/redbullracing/2026redbullracinglogo.webp')
    expect(teamLogo('mercedes')).toContain('2026mercedeslogowhite.webp') // black logo: white version
    expect(teamLogo('sauber')).toContain('/2024/kicksauber/')
    expect(teamLogo('toro_rosso')).toBeNull()
  })
})
