import { useEffect, useState } from 'react'
import { getNextRace } from '../api'
import NextRaceCard from '../components/NextRaceCard'
import Status from '../components/Status'

export default function Home() {
  const [race, setRace] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    getNextRace()
      .then(setRace)
      .catch(setError)
  }, [])

  if (!race) return <Status loading={!error} error={error} />

  // Backend returns { message } when the season is over.
  if (!race.next_session) {
    return <p className="py-16 text-center text-xl text-gray-400">{race.message}</p>
  }

  return <NextRaceCard race={race} />
}
