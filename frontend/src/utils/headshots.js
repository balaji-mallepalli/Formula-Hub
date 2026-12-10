import { useEffect, useState } from 'react'
import { getHeadshots } from '../api'
import { photoFolder } from './teams'

// Driver photos, {code: formula1.com URL}, loaded once per visit and shared by every photo.
// These come from OpenF1 and live in an old formula1.com folder that keeps each driver's
// last uploaded photo, often in a previous team's suit: seasonPhoto() is tried first.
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

/** formula1.com's id for a driver, e.g. "lewham01": from their old photo link, else made the
 *  same way from their name (first 3 letters of the first and last names). */
export function f1DriverId(oldUrl, name = '') {
  const fromUrl = oldUrl?.match(/\/drivers\/[A-Z]\/([A-Z]+\d\d)_/)
  if (fromUrl) return fromUrl[1].toLowerCase()
  const words = name
    .normalize('NFD')
    .replace(/[^a-zA-Z\s]/g, '')
    .toLowerCase()
    .split(/\s+/)
    .filter(Boolean)
  return words.length > 1 ? `${words[0].slice(0, 3)}${words.at(-1).slice(0, 3)}01` : null
}

/** The driver in their team's suit for that season (2024 onwards), cropped to head and
 *  shoulders around the face, at 96 or 224 px. Null when formula1.com has no such folder. */
export function seasonPhoto(driverId, teamId, season, px) {
  const folder = photoFolder(teamId, season)
  if (!folder || !driverId) return null
  const w = px > 48 ? 224 : 96
  return (
    `https://media.formula1.com/image/upload/c_thumb,g_face,w_${w},h_${w},z_0.6/q_auto/v1740000000/` +
    `common/f1/${season}/${folder}/${driverId}/${season}${folder}${driverId}right.webp`
  )
}

/** formula1.com serves each photo at 93 px ("1col") and 206 px ("2col"). */
export const sized = (url, px) => (px > 48 ? url.replace('/1col/', '/2col/') : url)

/** "Max Verstappen" -> "MV", "Zhou" -> "Z" */
export function initials(name = '') {
  const words = name.split(/\s+/).filter(Boolean)
  return words.length > 1 ? (words[0][0] + words.at(-1)[0]).toUpperCase() : (words[0]?.[0] ?? '').toUpperCase()
}
