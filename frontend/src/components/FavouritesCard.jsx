import { Star } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { getResults, getStandings } from '../api'
import { driverPath, teamPath } from '../utils/links'
import DriverPhoto from './DriverPhoto'
import TeamLogo from './TeamLogo'

const ordinal = (n) => {
  const s = ['th', 'st', 'nd', 'rd']
  const v = n % 100
  return n + (s[(v - 20) % 10] || s[v] || s[0])
}

// "12 points behind Lando Norris" / "leads by 13 points" / "level with ..."
function gap(rows, row, name) {
  const [leader, second] = rows
  const points = (n) => `${n} ${n === 1 ? 'point' : 'points'}`
  if (row === leader) {
    const lead = second ? leader.points - second.points : 0
    return lead > 0 ? `leads by ${points(lead)}` : 'joint leader'
  }
  const behind = leader.points - row.points
  return behind ? `${points(behind)} behind ${name(leader)}` : `level with ${name(leader)}`
}

// How the driver did in the latest race: "Finished 3rd", "Not classified (Engine)"
function lastRaceLine(result) {
  if (!result) return 'Did not take part'
  const pos = Number(result.position)
  return pos ? `Finished ${ordinal(pos)}` : `Not classified (${result.status})`
}

/** Home: how the signed-in user's favourite driver and team are doing this season. */
export default function FavouritesCard({ user, year, lastRace }) {
  const [data, setData] = useState(null)
  const { favourite_driver: driverId, favourite_team: teamId } = user

  useEffect(() => {
    let current = true
    Promise.all([
      getStandings(year, 'drivers'),
      getStandings(year, 'constructors'),
      getResults(year, lastRace.round).catch(() => null),
    ])
      .then(([drivers, teams, race]) => current && setData({ drivers: drivers.standings, teams: teams.standings, race }))
      .catch(() => current && setData(null))
    return () => {
      current = false
    }
  }, [year, lastRace.round])

  if (!data) return null
  const driver = data.drivers.find((r) => r.driver.id === driverId)
  const team = data.teams.find((r) => r.team.id === teamId)
  // A favourite from an earlier season, not racing this year, shows nothing
  if (!driver && !team) return null

  const results = data.race?.results ?? []
  const driverResult = driver && results.find((r) => r.driver.id === driverId)
  const teamResults = team ? results.filter((r) => r.team.id === teamId) : []
  const teamPoints = teamResults.reduce((sum, r) => sum + r.points, 0)

  const items = []
  if (driver) {
    items.push({
      key: 'driver',
      label: 'Your driver',
      name: driver.driver.name,
      to: driverPath(driverId, year),
      visual: (
        <DriverPhoto code={driver.driver.code} name={driver.driver.name} teamId={driver.team?.id} season={year} size={56} />
      ),
      position: driver.position,
      points: driver.points,
      gap: gap(data.drivers, driver, (r) => r.driver.name),
      last: lastRaceLine(driverResult),
    })
  }
  if (team) {
    items.push({
      key: 'team',
      label: 'Your team',
      name: team.team.name,
      to: teamPath(teamId, year),
      visual: (
        <span className="flex w-14 shrink-0 justify-center pt-1">
          <TeamLogo id={team.team.id} name={team.team.name} height={28} />
        </span>
      ),
      position: team.position,
      points: team.points,
      gap: gap(data.teams, team, (r) => r.team.name),
      last: teamResults.length ? `Scored ${teamPoints} ${teamPoints === 1 ? 'point' : 'points'}` : 'Did not take part',
    })
  }

  return (
    <section className={`grid gap-4 ${items.length > 1 ? 'md:grid-cols-2' : ''}`}>
      {items.map((item) => (
        <div key={item.key} className="flex gap-4 rounded-xl border border-f1-line bg-f1-panel p-5">
          {item.visual}
          <div className="min-w-0 flex-1">
            <p className="flex items-center gap-1.5 text-sm text-gray-400">
              <Star size={14} strokeWidth={1.75} aria-hidden="true" />
              {item.label}
            </p>
            <div className="mt-1 flex flex-wrap items-baseline justify-between gap-x-4">
              <h2 className="truncate text-xl font-semibold">
                <Link to={item.to} className="hover:underline">
                  {item.name}
                </Link>
              </h2>
              <p className="text-sm text-gray-300">
                <span className="text-2xl font-semibold text-white tabular-nums">{ordinal(Number(item.position))}</span>{' '}
                with <span className="tabular-nums">{item.points}</span> points
              </p>
            </div>
            <p className="mt-2 text-sm text-gray-400">
              {item.gap[0].toUpperCase() + item.gap.slice(1)}. {item.last} at the {lastRace.name}.
            </p>
          </div>
        </div>
      ))}
    </section>
  )
}
