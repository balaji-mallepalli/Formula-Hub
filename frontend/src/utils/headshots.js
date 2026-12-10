import { useEffect, useState } from 'react'
import { getHeadshots } from '../api'

// Driver photos, {code: formula1.com URL}, loaded once per visit and shared by every photo
let loaded = null
let request = null

function loadHeadshots() {
  request ??= getHeadshots()
    .catch(() => ({})) // no photos is fine: initials show instead
    .then((map) => (loaded = map))
  return request
}

export function useHeadshots() {
  const [map, setMap] = useState(loaded)
  useEffect(() => {
    if (!loaded) loadHeadshots().then(setMap)
  }, [])
  return map ?? {}
}

/** formula1.com serves each photo at 93 px ("1col") and 206 px ("2col"). */
export const sized = (url, px) => (px > 48 ? url.replace('/1col/', '/2col/') : url)

/** "Max Verstappen" -> "MV", "Zhou" -> "Z" */
export function initials(name = '') {
  const words = name.split(/\s+/).filter(Boolean)
  return words.length > 1 ? (words[0][0] + words.at(-1)[0]).toUpperCase() : (words[0]?.[0] ?? '').toUpperCase()
}
