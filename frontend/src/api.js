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

// round: a number, or "last" for the most recent race
export const getResults = (year, round) => request(`/results/${year}/${round}`)
export const getStrategy = (year, round) => request(`/strategy/${year}/${round}`)
export const getReplay = (year, round) => request(`/replay/${year}/${round}`)

// session: "qualifying" | "sprint_qualifying" | "sprint" | "race"
export const getSessionLaps = (year, round, session) =>
  request(`/telemetry/${year}/${round}?session=${session}`)
export const getTelemetry = (year, round, session, a, b) =>
  request(`/telemetry/${year}/${round}/compare?session=${session}&a=${a}&b=${b}`)

/**
 * Ask the rules chatbot. The backend streams Server-Sent Events:
 * "tool" (each lookup the assistant makes), "sources" (rulebook articles found),
 * "token" (many), then "done" or "error".
 * handlers: { onTool(step), onSources(list), onToken(text) }. Resolves when complete.
 */
export async function streamChat(message, history, { onTool, onSources, onToken }) {
  const res = await fetch('/api/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message, history }),
  })
  if (!res.ok) throw await toError(res)

  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = ''
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += value
    // Events are separated by a blank line; keep any incomplete event in the buffer
    const events = buffer.split('\n\n')
    buffer = events.pop()
    for (const raw of events) {
      const event = raw.match(/^event: (.+)$/m)?.[1]
      const data = JSON.parse(raw.match(/^data: (.*)$/m)?.[1] ?? 'null')
      if (event === 'tool') onTool(data)
      else if (event === 'sources') onSources(data)
      else if (event === 'token') onToken(data)
      else if (event === 'error') throw new Error(data.detail)
    }
  }
}
