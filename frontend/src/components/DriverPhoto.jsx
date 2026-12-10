import { useState } from 'react'
import { f1DriverId, initials, seasonPhoto, sized, useHeadshots } from '../utils/headshots'
import { teamColor } from '../utils/teams'

/** A driver's photo in a circle ringed in the team colour. Tried in turn: the photo in that
 *  season's team suit (2024 onwards), their latest photo from OpenF1 (2023 onwards), then
 *  their initials. */
export default function DriverPhoto({ code, name, teamId, season, size = 32, className = '' }) {
  const oldUrl = useHeadshots()[code]
  const sources = [
    seasonPhoto(f1DriverId(oldUrl, name), teamId, Number(season), size),
    oldUrl && sized(oldUrl, size),
  ].filter(Boolean)
  const [failed, setFailed] = useState([]) // sources that didn't load
  const src = sources.find((s) => !failed.includes(s))
  const showPhoto = !!src
  return (
    <span
      className={`relative inline-flex shrink-0 items-center justify-center overflow-hidden rounded-full bg-f1-dark ring-2 ${className}`}
      style={{ width: size, height: size, '--tw-ring-color': teamColor(teamId) }}
    >
      {showPhoto ? (
        <img
          key={src}
          src={src}
          alt={name ?? code}
          width={size}
          height={size}
          loading="lazy"
          referrerPolicy="no-referrer"
          onError={() => setFailed((f) => [...f, src])}
          className="h-full w-full object-cover object-top"
        />
      ) : (
        <span
          className="font-semibold text-gray-300"
          style={{ fontSize: Math.max(10, size * 0.36) }}
          aria-label={name ?? code}
        >
          {initials(name) || code}
        </span>
      )}
    </span>
  )
}
