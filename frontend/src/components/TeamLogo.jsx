import { useState } from 'react'
import { teamColor, teamLogo } from '../utils/teams'

/** A team's logo at a fixed height; the team-colour bar for teams without one. */
export default function TeamLogo({ id, name, height = 20, className = '' }) {
  const url = teamLogo(id)
  const [failed, setFailed] = useState(false)
  if (!url || failed) {
    return (
      <span
        className={`w-1 shrink-0 rounded ${className}`}
        style={{ height, background: teamColor(id) }}
        aria-hidden="true"
      />
    )
  }
  return (
    <img
      src={url}
      alt={name ? `${name} logo` : ''}
      loading="lazy"
      referrerPolicy="no-referrer"
      onError={() => setFailed(true)}
      className={`w-auto shrink-0 object-contain ${className}`}
      style={{ height, maxWidth: height * 4 }}
    />
  )
}
