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
