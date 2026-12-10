import { describe, expect, it } from 'vitest'
import { f1DriverId, photoSources, seasonPhoto, initials, sized } from './headshots'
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

const OLD = 'https://media.formula1.com/d_driver_fallback_image.png/content/dam/fom-website/drivers/L/LEWHAM01_Lewis_Hamilton/lewham01.png.transform/1col/image.png'

describe('f1DriverId', () => {
  it('reads the id from the old photo link', () => {
    expect(f1DriverId(OLD, 'Lewis Hamilton')).toBe('lewham01')
  })

  it('builds it from the name for drivers OpenF1 has no photo of', () => {
    expect(f1DriverId(undefined, 'Rafael Câmara')).toBe('rafcam01')
    expect(f1DriverId(undefined, 'Andrea Kimi Antonelli')).toBe('andant01')
    expect(f1DriverId(undefined, 'Nico Hülkenberg')).toBe('nichul01')
  })

  it('gives up on a single name', () => {
    expect(f1DriverId(undefined, 'Zhou')).toBeNull()
  })
})

describe('seasonPhoto', () => {
  it("points at that season's team folder", () => {
    expect(seasonPhoto('lewham01', 'ferrari', 2026, 40)).toContain(
      'common/f1/2026/ferrari/lewham01/2026ferrarilewham01right.webp',
    )
  })

  it("uses 2024's own folder names", () => {
    expect(seasonPhoto('yuktsu01', 'rb', 2024, 40)).toContain('/2024/rb/yuktsu01/2024rbyuktsu01right.webp')
    expect(seasonPhoto('olibea01', 'haas', 2026, 40)).toContain('/2026/haasf1team/olibea01/')
  })

  it('has nothing before 2024 or for teams without a folder', () => {
    expect(seasonPhoto('lewham01', 'mercedes', 2023, 40)).toBeNull()
    expect(seasonPhoto('sebvet01', 'racing_point', 2026, 40)).toBeNull()
  })

  it('asks for a bigger image for big circles', () => {
    expect(seasonPhoto('lewham01', 'ferrari', 2026, 112)).toContain('w_224,h_224')
    expect(seasonPhoto('lewham01', 'ferrari', 2026, 28)).toContain('w_96,h_96')
  })
})

describe('photoSources', () => {
  const urls = { HAM: OLD }
  const teams = { HAM: { ferrari: [2026, 2025], mercedes: [2024] } }
  const photos = (teamId, season) => photoSources({ code: 'HAM', name: 'Lewis Hamilton', teamId, season, size: 40, urls, teams })

  it("from 2024: that season's team photo, then the latest photo, in colour", () => {
    const [first, second] = photos('ferrari', 2026)
    expect(first.src).toContain('/2026/ferrari/lewham01/')
    expect(second).toEqual({ src: OLD, grey: false })
    expect(first.grey).toBe(false)
  })

  it("before 2024: the newest photo in the same team's suit first, in colour", () => {
    const [first] = photos('mercedes', 2020)
    expect(first.src).toContain('/2024/mercedes/lewham01/')
    expect(first.grey).toBe(false)
  })

  it('before 2024, with no photo for that team: their latest photo, in black and white', () => {
    const [first, second] = photos('mclaren', 2008)
    expect(first).toEqual({ src: expect.stringContaining('/2026/ferrari/lewham01/'), grey: true })
    expect(second).toEqual({ src: OLD, grey: true })
  })

  it('drivers who retired before 2024 have no photo', () => {
    const none = photoSources({ code: 'VET', name: 'Sebastian Vettel', teamId: 'ferrari', season: 2019, size: 40, urls, teams })
    expect(none).toEqual([])
  })
})
