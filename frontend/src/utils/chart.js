/** Move labels apart so none overlap: each ends up at least `gap` from its
 *  neighbours, as close as possible to where it wanted to be, in the same
 *  order, and inside [min, max] when there's room. `ys` keeps its order;
 *  returns the new positions in that same order. */
export function spreadLabels(ys, gap, min = -Infinity, max = Infinity) {
  const order = ys.map((y, i) => i).sort((a, b) => ys[a] - ys[b])
  const out = new Array(ys.length)
  // Top to bottom: push each label down until it clears the one above
  let previous = -Infinity
  for (const i of order) {
    out[i] = Math.max(ys[i], previous + gap, min)
    previous = out[i]
  }
  // Bottom to top: if that pushed labels past the bottom, push them back up
  let next = Infinity
  for (const i of [...order].reverse()) {
    out[i] = Math.min(out[i], next - gap, max)
    next = out[i]
  }
  return out
}

/** Round numbers for a y axis from 0 to at least `max`: about `count` steps. */
export function niceTicks(max, count = 4) {
  if (!(max > 0)) return [0]
  const raw = max / count
  const power = 10 ** Math.floor(Math.log10(raw))
  const step = [1, 2, 2.5, 5, 10].map((m) => m * power).find((s) => s >= raw)
  const ticks = []
  for (let t = 0; t < max + step; t += step) ticks.push(t)
  return ticks
}
