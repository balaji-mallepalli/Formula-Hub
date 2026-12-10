import { teamColor } from './teams'

// Perceptual colour distance (OKLab, x100): about 2 = barely visible,
// under ~20 = easy to mix up in a thin chart line.
function oklab(hex) {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  })
  const l = Math.cbrt(0.4122214708 * r + 0.5363282113 * g + 0.0514459929 * b)
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
  return [
    0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
    1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s,
    0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s,
  ]
}

export function colorDistance(a, b) {
  const [p, q] = [oklab(a), oklab(b)]
  return Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]) * 100
}

const MIN_DISTANCE = 20
// Below this, two chart lines look like one colour (Ferrari and Audi, Haas and Cadillac,
// Red Bull and the other blues): the later one is dashed.
const CLASH_DISTANCE = 10

/** Whether `color` is too close to any of `others` to tell apart in a chart line. */
export const clashes = (color, others) => others.some((c) => colorDistance(color, c) < CLASH_DISTANCE)
const FALLBACKS = ['#f0f0f0', '#ffd12e', '#c77dff']

/** Colours for a two-driver comparison: team colours, unless they're too alike
 *  (teammates, or two red teams) - then driver B gets a contrasting fallback. */
export function pairColors(teamA, teamB) {
  const a = teamColor(teamA)
  const b = teamColor(teamB)
  if (colorDistance(a, b) >= MIN_DISTANCE) return [a, b]
  return [a, FALLBACKS.find((c) => colorDistance(a, c) >= MIN_DISTANCE)]
}
