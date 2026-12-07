// Official-style Pirelli compound colours
const COMPOUNDS = {
  SOFT: { color: '#ff3333', letter: 'S', text: 'text-white' },
  MEDIUM: { color: '#ffd12e', letter: 'M', text: 'text-black' },
  HARD: { color: '#f0f0ec', letter: 'H', text: 'text-black' },
  INTERMEDIATE: { color: '#39b54a', letter: 'I', text: 'text-white' },
  WET: { color: '#0090d0', letter: 'W', text: 'text-white' },
  UNKNOWN: { color: '#6b6b7b', letter: '?', text: 'text-white' },
}

export const compound = (name) => COMPOUNDS[name] ?? COMPOUNDS.UNKNOWN
