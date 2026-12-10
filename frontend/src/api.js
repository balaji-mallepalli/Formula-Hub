// All backend calls go through "/api", which Vite proxies to FastAPI on :8000.

// FastAPI errors look like {"detail": "..."}, or for invalid input (422) a list of
// {loc, msg}: show the first problem. Fall back to the status code.
export function errorMessage(detail, status) {
  if (typeof detail === 'string') return detail
  const msg = Array.isArray(detail) && detail[0]?.msg
  if (msg) {
    const text = msg.replace(/^Value error, /, '')
    return text[0].toUpperCase() + text.slice(1).replace(/\.?$/, '.')
  }
  return `Request failed (${status})`
}

async function toError(res) {
  const body = await res.json().catch(() => null)
  const error = new Error(errorMessage(body?.detail, res.status))
  error.status = res.status
  return error
}

// The sign-in token (a JWT that lasts 24 h), kept between visits
const TOKEN_KEY = 'f1hub-token'
export const getToken = () => localStorage.getItem(TOKEN_KEY)
export const setToken = (token) =>
  token ? localStorage.setItem(TOKEN_KEY, token) : localStorage.removeItem(TOKEN_KEY)
// Fired when the backend no longer accepts the token (expired, or the account is gone)
export const SIGNED_OUT_EVENT = 'f1hub:signed-out'

function authHeaders() {
  const token = getToken()
  return token ? { Authorization: `Bearer ${token}` } : {}
}

async function request(path, { method = 'GET', body } = {}) {
  const res = await fetch(`/api${path}`, {
    method,
    headers: { ...authHeaders(), ...(body === undefined ? {} : { 'Content-Type': 'application/json' }) },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  if (res.status === 401 && getToken()) {
    setToken(null)
    window.dispatchEvent(new Event(SIGNED_OUT_EVENT))
  }
  if (!res.ok) throw await toError(res)
  return res.status === 204 ? null : res.json()
}

// Accounts
export const register = (name, email, password) =>
  request('/auth/register', { method: 'POST', body: { name, email, password } })
export const login = (email, password) => request('/auth/login', { method: 'POST', body: { email, password } })
export const getMe = () => request('/auth/me')
// { google_client_id } (null when Google sign-in is off)
export const getAuthConfig = () => request('/auth/config')
// accessToken: from Google's sign-in popup; signs in or makes the account
export const googleSignIn = (accessToken) =>
  request('/auth/google', { method: 'POST', body: { access_token: accessToken } })
// changes: any of { name, favourite_driver, favourite_team } (null clears a favourite)
export const updateMe = (changes) => request('/auth/me', { method: 'PATCH', body: changes })

// Predictions game
export const getNextPrediction = () => request('/predictions/next')
export const getPrediction = (year, round) => request(`/predictions/${year}/${round}`)
// picks: { p1, p2, p3, pole, fastest_lap } as driver ids
export const savePrediction = (year, round, picks) =>
  request(`/predictions/${year}/${round}`, { method: 'PUT', body: picks })
export const getLeaderboard = (year) => request(`/predictions/${year}/leaderboard`)
export const getMyPredictions = (year) => request(`/predictions/${year}/mine`)

// Saved Ask AI conversations (signed in)
export const listChats = () => request('/chats')
export const getChat = (id) => request(`/chats/${id}`)
export const createChat = (messages) => request('/chats', { method: 'POST', body: { messages } })
export const updateChat = (id, messages) => request(`/chats/${id}`, { method: 'PUT', body: { messages } })
export const deleteChat = (id) => request(`/chats/${id}`, { method: 'DELETE' })

export const getHome = () => request('/home')
export const getSeason = (year) => request(`/calendar/${year}`)

// kind: "drivers" | "constructors"
export const getStandings = (year, kind) => request(`/standings/${year}/${kind}`)
// Points after every round of a season, for the championship chart
export const getStandingsProgress = (year) => request(`/standings/${year}/progress`)

// Drivers and teams: a season's grid by team, a career, and one season race by race
export const getGrid = (year) => request(`/drivers/${year}`)
export const getDriver = (id) => request(`/drivers/${id}/profile`)
export const getDriverSeason = (id, year) => request(`/drivers/${id}/season/${year}`)
export const getTeam = (id) => request(`/teams/${id}/profile`)
export const getTeamSeason = (id, year) => request(`/teams/${id}/season/${year}`)

// round: a number, or "last" for the most recent race
export const getResults = (year, round) => request(`/results/${year}/${round}`)
export const getStrategy = (year, round) => request(`/strategy/${year}/${round}`)
export const getReplay = (year, round) => request(`/replay/${year}/${round}`)
export const getRaceEvents = (year, round) => request(`/events/${year}/${round}`)
export const getHeadshots = () => request('/media/headshots')
export const getPhotoTeams = () => request('/media/photo-teams')
export const getRecap = (year, round) => request(`/recap/${year}/${round}`)

// session: "qualifying" | "sprint_qualifying" | "sprint" | "race"
export const getSessionLaps = (year, round, session) =>
  request(`/telemetry/${year}/${round}?session=${session}`)
export const getTelemetry = (year, round, session, a, b) =>
  request(`/telemetry/${year}/${round}/compare?session=${session}&a=${a}&b=${b}`)

/**
 * Split streamed Server-Sent Events text into whole events.
 * Events are separated by a blank line; an incomplete event at the end comes back
 * as `rest`, to be put in front of the next chunk.
 * Returns { events: [{ event, data }], rest }, with data parsed from JSON.
 */
export function parseEvents(buffer) {
  const parts = buffer.split('\n\n')
  const rest = parts.pop()
  const events = []
  for (const raw of parts) {
    const event = raw.match(/^event: (.+)$/m)?.[1]
    const data = raw.match(/^data: (.*)$/m)?.[1]
    if (event === undefined && data === undefined) continue // blank or a comment
    events.push({ event, data: JSON.parse(data ?? 'null') })
  }
  return { events, rest }
}

// Give up on an answer when nothing arrives for this long
const STALL_MS = 90_000

/**
 * Ask the rules chatbot. The backend streams Server-Sent Events:
 * "tool" (each lookup the assistant makes), "sources" (rulebook articles found),
 * "token" (many), then "done" or "error".
 * handlers: { onTool(step), onSources(list), onToken(text) }. Resolves when complete.
 * options.signal stops the answer early: it then rejects with an error named "AbortError".
 */
export async function streamChat(message, history, { onTool, onSources, onToken }, { signal } = {}) {
  // Our own controller follows the caller's signal, and also fires when the answer stalls
  const controller = new AbortController()
  const abort = () => controller.abort()
  if (signal?.aborted) abort()
  signal?.addEventListener('abort', abort)
  let stalled = false
  let timer
  const resetTimer = () => {
    clearTimeout(timer)
    timer = setTimeout(() => {
      stalled = true
      controller.abort()
    }, STALL_MS)
  }

  try {
    resetTimer()
    const res = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message, history }),
      signal: controller.signal,
    })
    if (!res.ok) throw await toError(res)

    const reader = res.body.pipeThrough(new TextDecoderStream()).getReader()
    let buffer = ''
    for (;;) {
      const { value, done } = await reader.read()
      if (done) break
      resetTimer()
      const { events, rest } = parseEvents(buffer + value)
      buffer = rest
      for (const { event, data } of events) {
        if (event === 'tool') onTool(data)
        else if (event === 'sources') onSources(data)
        else if (event === 'token') onToken(data)
        else if (event === 'error') throw new Error(data.detail)
      }
    }
  } catch (e) {
    if (signal?.aborted) {
      const stopped = new Error('Stopped.')
      stopped.name = 'AbortError'
      throw stopped
    }
    if (stalled) throw new Error('No answer from the server. Try again.')
    throw e
  } finally {
    clearTimeout(timer)
    signal?.removeEventListener('abort', abort)
    controller.abort() // close the connection if an error event ended the answer early
  }
}
