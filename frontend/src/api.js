// All backend calls go through "/api", which Vite proxies to FastAPI on :8000.

// FastAPI errors look like {"detail": "..."}; fall back to the status code
async function toError(res) {
  const body = await res.json().catch(() => null)
  const error = new Error(body?.detail ?? `Request failed (${res.status})`)
  error.status = res.status
  return error
}

async function request(path) {
  const res = await fetch(`/api${path}`)
  if (!res.ok) throw await toError(res)
  return res.json()
}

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
