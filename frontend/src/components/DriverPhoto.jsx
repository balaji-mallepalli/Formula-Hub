import { useState } from 'react'
import { initials, photoSources, useHeadshots } from '../utils/headshots'
import { teamColor } from '../utils/teams'

/** A driver's photo in a circle ringed in the team colour, in that team's suit when
 *  formula1.com has one; else in black and white from another team (see photoSources);
 *  their initials when there is no photo at all. */
export default function DriverPhoto({ code, name, teamId, season, size = 32, className = '' }) {
  const { urls, teams } = useHeadshots()
  const sources = photoSources({ code, name, teamId, season, size, urls, teams })
  const [failed, setFailed] = useState([]) // sources that didn't load
  const photo = sources.find((s) => !failed.includes(s.src))
  const showPhoto = !!photo
  return (
    <span
      className={`relative inline-flex shrink-0 items-center justify-center overflow-hidden rounded-full bg-f1-dark ring-2 ${className}`}
      style={{ width: size, height: size, '--tw-ring-color': teamColor(teamId) }}
    >
      {showPhoto ? (
        <img
          key={photo.src}
          src={photo.src}
          alt={name ?? code}
          title={photo.grey ? 'Photo from a later season with another team' : undefined}
          width={size}
          height={size}
          loading="lazy"
          referrerPolicy="no-referrer"
          onError={() => setFailed((f) => [...f, photo.src])}
          className={`h-full w-full object-cover object-top ${photo.grey ? 'grayscale' : ''}`}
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
