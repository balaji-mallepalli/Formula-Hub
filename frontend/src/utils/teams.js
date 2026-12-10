// Team colours keyed by Jolpica constructorId: F1's official 2026 colours, as OpenF1 gives
// them (drivers endpoint, team_colour). Kick Sauber has its last (2025) colour. Past seasons
// use these too. Some are hard to tell apart (Ferrari and Audi, Haas and Cadillac), so charts
// add a second cue: see colors.js.
const TEAM_COLORS = {
  mercedes: '#00d7b6',
  ferrari: '#ed1131',
  red_bull: '#4781d7',
  mclaren: '#f47600',
  aston_martin: '#229971',
  alpine: '#00a1e8',
  williams: '#1868db',
  rb: '#6c98ff',
  haas: '#9c9fa2',
  sauber: '#01c00e',
  audi: '#f50537',
  cadillac: '#909090',
  // Teams that no longer race (their last colours)
  alphatauri: '#5e8faa',
  toro_rosso: '#469bff',
  alfa: '#c92d4b',
  racing_point: '#f596c8',
  renault: '#fff500',
  force_india: '#f596c8',
}

export const teamColor = (teamId) => TEAM_COLORS[teamId] ?? '#888888'

// Team logos from formula1.com, keyed by Jolpica constructorId: [folder year, name, version].
// Full colour, except teams whose logo is black or silver, which would vanish on our dark
// background: those use formula1.com's white version. Teams that no longer race have none,
// and callers fall back to the colour bar.
const LOGOS = {
  mercedes: ['2026', 'mercedes', 'logowhite'],
  ferrari: ['2026', 'ferrari', 'logo'],
  red_bull: ['2026', 'redbullracing', 'logo'],
  mclaren: ['2026', 'mclaren', 'logo'],
  aston_martin: ['2026', 'astonmartin', 'logowhite'],
  alpine: ['2026', 'alpine', 'logo'],
  williams: ['2026', 'williams', 'logo'],
  rb: ['2026', 'racingbulls', 'logo'],
  haas: ['2026', 'haasf1team', 'logo'],
  audi: ['2026', 'audi', 'logowhite'],
  cadillac: ['2026', 'cadillac', 'logowhite'],
  sauber: ['2024', 'kicksauber', 'logo'], // only in 2024's folder
}

// formula1.com's folder of driver photos for each team, from 2024 (no such photos before).
// The photos show that season's race suit, so a driver who changed team looks right.
const PHOTO_FOLDERS = {
  mercedes: 'mercedes',
  ferrari: 'ferrari',
  red_bull: 'redbullracing',
  mclaren: 'mclaren',
  aston_martin: 'astonmartin',
  alpine: 'alpine',
  williams: 'williams',
  rb: 'racingbulls',
  haas: 'haasf1team',
  sauber: 'kicksauber',
  audi: 'audi',
  cadillac: 'cadillac',
}
const PHOTO_FOLDERS_2024 = { rb: 'rb', haas: 'haas' }
export const FIRST_PHOTO_SEASON = 2024

export function photoFolder(teamId, season) {
  if (!(season >= FIRST_PHOTO_SEASON)) return null
  return (season === 2024 && PHOTO_FOLDERS_2024[teamId]) || PHOTO_FOLDERS[teamId] || null
}

export function teamLogo(teamId) {
  const logo = LOGOS[teamId]
  if (!logo) return null
  const [year, name, version] = logo
  return `https://media.formula1.com/image/upload/c_fit,h_96/q_auto/v1740000000/common/f1/${year}/${name}/${year}${name}${version}.webp`
}
