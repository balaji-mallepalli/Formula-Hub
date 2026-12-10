import { useState } from 'react'
import { initials, sized, useHeadshots } from '../utils/headshots'
import { teamColor } from '../utils/teams'

/** A driver's photo in a circle ringed in the team colour; initials when there is no photo
 *  (drivers before 2023, or when formula1.com doesn't answer). */
export default function DriverPhoto({ code, name, teamId, size = 32, className = '' }) {
  const url = useHeadshots()[code]
  const [failed, setFailed] = useState(false)
  const showPhoto = url && !failed
  return (
    <span
      className={`relative inline-flex shrink-0 items-center justify-center overflow-hidden rounded-full bg-f1-dark ring-2 ${className}`}
      style={{ width: size, height: size, '--tw-ring-color': teamColor(teamId) }}
    >
      {showPhoto ? (
        <img
          src={sized(url, size)}
          alt={name ?? code}
          width={size}
          height={size}
          loading="lazy"
          referrerPolicy="no-referrer"
          onError={() => setFailed(true)}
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
