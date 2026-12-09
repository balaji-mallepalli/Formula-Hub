import { useEffect, useRef, useState } from 'react'
import { getAuthConfig } from '../api'

// Google's own "Sign in with Google" button (Google Identity Services). It gives back
// an ID token ("credential"), which the backend checks with Google.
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

/** "Continue with Google", then an "or" line above the email form. Shows nothing when
 *  the server has no Google client ID, or Google's script can't load. */
export default function GoogleButton({ onCredential }) {
  const box = useRef(null)
  const [clientId, setClientId] = useState(null)
  const [failed, setFailed] = useState(false)
  // The latest handler, without re-drawing Google's button when it changes
  const handler = useRef(onCredential)
  useEffect(() => {
    handler.current = onCredential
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
        if (!current || !box.current) return
        const { id } = window.google.accounts
        id.initialize({ client_id: clientId, callback: ({ credential }) => handler.current(credential) })
        id.renderButton(box.current, {
          theme: 'filled_black',
          size: 'large',
          text: 'continue_with',
          shape: 'rectangular',
          // Google draws 200 to 400 px wide
          width: Math.min(400, Math.max(200, box.current.offsetWidth)),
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
      <div ref={box} className="flex h-10 justify-center" />
      <div className="flex items-center gap-3 text-xs text-gray-500" aria-hidden="true">
        <span className="h-px flex-1 bg-f1-line" />
        or
        <span className="h-px flex-1 bg-f1-line" />
      </div>
    </>
  )
}
