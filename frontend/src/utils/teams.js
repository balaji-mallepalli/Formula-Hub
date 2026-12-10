// Team colours keyed by Jolpica constructorId (approximate livery colours).
const TEAM_COLORS = {
  mercedes: '#27f4d2',
  ferrari: '#e8002d',
  red_bull: '#3671c6',
  mclaren: '#ff8000',
  aston_martin: '#229971',
  alpine: '#00a1e8',
  williams: '#64c4ff',
  rb: '#6692ff',
  haas: '#b6babd',
  sauber: '#52e252',
  audi: '#f50537',
  cadillac: '#d4af37',
  // Older names, for past seasons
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

export function teamLogo(teamId) {
  const logo = LOGOS[teamId]
  if (!logo) return null
  const [year, name, version] = logo
  return `https://media.formula1.com/image/upload/c_fit,h_96/q_auto/v1740000000/common/f1/${year}/${name}/${year}${name}${version}.webp`
}
