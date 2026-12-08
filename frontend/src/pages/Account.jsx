import { startTransition, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { getStandings } from '../api'
import { useAuth } from '../context/AuthContext'
import { teamColor } from '../utils/teams'
import { CURRENT_YEAR } from '../utils/time'

const field =
  'w-full rounded-lg border border-f1-line bg-f1-dark px-3 py-2 outline-none transition-colors focus:border-gray-400'

// This season's drivers and teams; before its first race, last season's
async function loadOptions() {
  for (const year of [CURRENT_YEAR, CURRENT_YEAR - 1]) {
    const [drivers, teams] = await Promise.all([getStandings(year, 'drivers'), getStandings(year, 'constructors')])
    if (drivers.standings.length) return { drivers: drivers.standings, teams: teams.standings }
  }
  return { drivers: [], teams: [] }
}

export default function Account() {
  const { user, updateProfile, logout } = useAuth()
  const navigate = useNavigate()
  const [options, setOptions] = useState(null)
  const [form, setForm] = useState({
    name: user.name,
    favourite_driver: user.favourite_driver ?? '',
    favourite_team: user.favourite_team ?? '',
  })
  const [status, setStatus] = useState(null) // { ok, text }
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    loadOptions().then(setOptions).catch(() => setOptions({ drivers: [], teams: [] }))
  }, [])

  async function save(e) {
    e.preventDefault()
    setBusy(true)
    setStatus(null)
    try {
      await updateProfile({
        name: form.name,
        favourite_driver: form.favourite_driver || null,
        favourite_team: form.favourite_team || null,
      })
      setStatus({ ok: true, text: 'Saved.' })
    } catch (err) {
      setStatus({ ok: false, text: err.message })
    }
    setBusy(false)
  }

  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }))
  const driver = options?.drivers.find((d) => d.driver.id === form.favourite_driver)

  return (
    <div className="mx-auto max-w-lg">
      <h1 className="text-3xl font-black uppercase italic">Your account</h1>
      <p className="mt-1 text-sm text-gray-400">Signed in as {user.email}</p>

      <form onSubmit={save} className="mt-6 space-y-5 rounded-xl border border-f1-line bg-f1-panel p-5">
        <label className="block text-sm">
          <span className="mb-1 block font-medium text-gray-300">Name</span>
          <input value={form.name} onChange={set('name')} required maxLength={50} className={field} />
          <span className="mt-1 block text-xs text-gray-500">Shown on the predictions leaderboard.</span>
        </label>

        <label className="block text-sm">
          <span className="mb-1 block font-medium text-gray-300">Favourite driver</span>
          <div className="flex items-center gap-2">
            <span
              className="h-8 w-1 shrink-0 rounded"
              style={{ backgroundColor: driver ? teamColor(driver.team?.id) : 'transparent' }}
            />
            <select value={form.favourite_driver} onChange={set('favourite_driver')} className={field} disabled={!options}>
              <option value="">None</option>
              {options?.drivers.map((d) => (
                <option key={d.driver.id} value={d.driver.id}>
                  {d.driver.name} ({d.team?.name})
                </option>
              ))}
            </select>
          </div>
          <span className="mt-1 block text-xs text-gray-500">
            Followed on the home page and highlighted in the standings.
          </span>
        </label>

        <label className="block text-sm">
          <span className="mb-1 block font-medium text-gray-300">Favourite team</span>
          <div className="flex items-center gap-2">
            <span
              className="h-8 w-1 shrink-0 rounded"
              style={{ backgroundColor: form.favourite_team ? teamColor(form.favourite_team) : 'transparent' }}
            />
            <select value={form.favourite_team} onChange={set('favourite_team')} className={field} disabled={!options}>
              <option value="">None</option>
              {options?.teams.map((t) => (
                <option key={t.team.id} value={t.team.id}>
                  {t.team.name}
                </option>
              ))}
            </select>
          </div>
        </label>

        <div className="flex items-center gap-3">
          <button
            type="submit"
            disabled={busy}
            className="rounded-lg bg-f1-red px-5 py-2 font-semibold transition-colors hover:bg-red-700 disabled:opacity-50"
          >
            Save
          </button>
          {status && (
            <p role="status" className={`text-sm ${status.ok ? 'text-gray-300' : 'text-f1-red'}`}>
              {status.text}
            </p>
          )}
        </div>
      </form>

      <button
        onClick={() => {
          // The router navigates in a transition; signing out in the same one keeps this
          // protected page from first redirecting to the sign-in page
          startTransition(() => {
            navigate('/')
            logout()
          })
        }}
        className="mt-6 text-sm text-gray-400 transition-colors hover:text-white"
      >
        Sign out
      </button>
    </div>
  )
}
