import { useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import GoogleButton from './GoogleButton'

const input =
  'w-full rounded-lg border border-f1-line bg-f1-dark px-3 py-2 outline-none transition-colors focus:border-gray-400'

/** The sign-in and register card. `fields` are the inputs to show; `onSubmit`
 *  gets their values and throws on failure (its message is shown). */
export default function AuthForm({ title, intro, fields, submitLabel, onSubmit, footer }) {
  const navigate = useNavigate()
  const { loginWithGoogle } = useAuth()
  const [params] = useSearchParams()
  const [values, setValues] = useState({})
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  // Only go back to pages on this site
  const next = params.get('next')?.startsWith('/') ? params.get('next') : '/'

  // Signs in, then goes back to the page that asked for it
  async function attempt(signIn) {
    setBusy(true)
    setError(null)
    try {
      await signIn()
      navigate(next, { replace: true })
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  function submit(e) {
    e.preventDefault()
    attempt(() => onSubmit(values))
  }

  return (
    <div className="mx-auto max-w-sm pt-4 sm:pt-10">
      <h1 className="text-3xl font-black uppercase italic">{title}</h1>
      <p className="mt-1 text-sm text-gray-400">{intro}</p>
      <form onSubmit={submit} className="mt-6 space-y-4 rounded-xl border border-f1-line bg-f1-panel p-5">
        <GoogleButton
          onToken={(token) => attempt(() => loginWithGoogle(token))}
          onError={setError}
          disabled={busy}
        />
        {fields.map((f) => (
          <label key={f.name} className="block text-sm">
            <span className="mb-1 block font-medium text-gray-300">{f.label}</span>
            <input
              name={f.name}
              type={f.type ?? 'text'}
              autoComplete={f.autoComplete}
              required
              minLength={f.minLength}
              value={values[f.name] ?? ''}
              onChange={(e) => setValues((v) => ({ ...v, [f.name]: e.target.value }))}
              className={input}
            />
            {f.hint && <span className="mt-1 block text-xs text-gray-500">{f.hint}</span>}
          </label>
        ))}
        {error && (
          <p role="alert" className="rounded-lg border border-f1-red/50 bg-f1-red/10 px-3 py-2 text-sm">
            {error}
          </p>
        )}
        <button
          type="submit"
          disabled={busy}
          className="w-full rounded-lg bg-f1-red py-2.5 font-semibold transition-colors hover:bg-red-700 disabled:opacity-50"
        >
          {busy ? 'One moment…' : submitLabel}
        </button>
      </form>
      <p className="mt-4 text-center text-sm text-gray-400">
        {footer.text}{' '}
        <Link to={`${footer.to}${params.toString() ? `?${params}` : ''}`} className="font-medium text-white hover:underline">
          {footer.link}
        </Link>
      </p>
    </div>
  )
}
