import { useEffect, useRef, useState } from 'react'
import { getAuthConfig } from '../api'

// Google's sign-in popup (Google Identity Services, token model). The button is ours, so
// it matches the form; clicking it opens Google's account chooser, which gives back an
// access token. The backend checks that token with Google before signing in.
const SCRIPT_URL = 'https://accounts.google.com/gsi/client'

// Loaded once per visit, however many times the button is shown
let configRequest
let scriptRequest
const loadConfig = () => (configRequest ??= getAuthConfig().catch(() => ({ google_client_id: null })))

function loadScript() {
  scriptRequest ??= new Promise((resolve, reject) => {
    const script = document.createElement('script')
    script.src = SCRIPT_URL
    script.async = true
    script.onload = resolve
    script.onerror = () => {
      scriptRequest = null // e.g. blocked by an extension: try again next time
      reject(new Error('Google sign-in could not load.'))
    }
    document.head.append(script)
  })
  return scriptRequest
}

/** Google's "G", in the colours Google asks sign-in buttons to keep */
function GoogleMark() {
  return (
    <svg viewBox="0 0 48 48" className="size-[18px] shrink-0" aria-hidden="true">
      <path
        fill="#EA4335"
        d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z"
      />
      <path
        fill="#4285F4"
        d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z"
      />
      <path
        fill="#FBBC05"
        d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z"
      />
      <path
        fill="#34A853"
        d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"
      />
    </svg>
  )
}

/** "Continue with Google", then an "or with email" line above the email form. Shows
 *  nothing when the server has no Google client ID, or Google's script can't load.
 *  `onToken` gets Google's access token; `onError` gets a message to show. */
export default function GoogleButton({ onToken, onError, disabled }) {
  const [clientId, setClientId] = useState(null)
  const [failed, setFailed] = useState(false)
  const tokenClient = useRef(null)
  // The latest handlers, for Google's callbacks
  const handlers = useRef({ onToken, onError })
  useEffect(() => {
    handlers.current = { onToken, onError }
  })

  useEffect(() => {
    let current = true
    loadConfig().then((c) => current && setClientId(c.google_client_id))
    return () => {
      current = false
    }
  }, [])

  useEffect(() => {
    if (!clientId) return
    let current = true
    loadScript()
      .then(() => {
        if (!current) return
        tokenClient.current = window.google.accounts.oauth2.initTokenClient({
          client_id: clientId,
          scope: 'openid email profile',
          prompt: 'select_account',
          callback: (response) => {
            if (response.access_token) handlers.current.onToken(response.access_token)
            // Saying no on Google's screen isn't an error
            else if (response.error !== 'access_denied') handlers.current.onError("Google sign-in didn't work. Try again.")
          },
          error_callback: (error) => {
            // Closing Google's window isn't an error either
            if (error.type === 'popup_failed_to_open') {
              handlers.current.onError('Allow pop-ups for this site to continue with Google.')
            }
          },
        })
      })
      .catch(() => current && setFailed(true))
    return () => {
      current = false
    }
  }, [clientId])

  if (!clientId || failed) return null
  return (
    <>
      <button
        type="button"
        disabled={disabled}
        // Google's window has to open straight from the click, or browsers block it
        onClick={() => tokenClient.current?.requestAccessToken()}
        className="flex h-11 w-full items-center justify-center gap-3 rounded-lg border border-f1-line bg-f1-dark font-medium outline-none transition-colors hover:border-gray-500 hover:bg-white/5 focus-visible:border-gray-400 focus-visible:ring-1 focus-visible:ring-gray-400 disabled:opacity-50"
      >
        <GoogleMark />
        Continue with Google
      </button>
      <div className="flex items-center gap-3 text-xs text-gray-500" aria-hidden="true">
        <span className="h-px flex-1 bg-f1-line" />
        or with email
        <span className="h-px flex-1 bg-f1-line" />
      </div>
    </>
  )
}
