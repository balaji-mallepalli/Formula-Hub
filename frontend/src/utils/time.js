// Times from the backend are UTC ISO strings. These helpers show them in the
// browser's own timezone (IST for you).

const dateTimeFormat = new Intl.DateTimeFormat(undefined, {
  weekday: 'short',
  day: 'numeric',
  month: 'short',
  hour: '2-digit',
  minute: '2-digit',
})

const dateFormat = new Intl.DateTimeFormat(undefined, {
  day: 'numeric',
  month: 'short',
})

// Race dates from Jolpica are plain days ("2026-12-06"): format them in UTC so
// they don't shift a day in timezones west of Greenwich
const dayFormat = new Intl.DateTimeFormat(undefined, {
  day: 'numeric',
  month: 'short',
  year: 'numeric',
  timeZone: 'UTC',
})

export const formatLocal = (iso) => dateTimeFormat.format(new Date(iso))
export const formatDay = (day) => dayFormat.format(new Date(day))
export const formatDate = (iso) => dateFormat.format(new Date(iso))
export const CURRENT_YEAR = new Date().getFullYear()
export const isPast = (iso) => new Date(iso) <= new Date()

// Remaining time until `iso`, split into days/hours/minutes/seconds.
export function timeLeft(iso) {
  const ms = Math.max(0, new Date(iso) - new Date())
  const total = Math.floor(ms / 1000)
  return {
    done: ms === 0,
    d: Math.floor(total / 86400),
    h: Math.floor((total % 86400) / 3600),
    m: Math.floor((total % 3600) / 60),
    s: total % 60,
  }
}

// 81.695 -> "1:21.695"
export function formatLapTime(seconds) {
  // Round to milliseconds first, so 59.9996 becomes 1:00.000 and not "60.000"
  const ms = Math.round(seconds * 1000)
  const m = Math.floor(ms / 60000)
  const s = ((ms - m * 60000) / 1000).toFixed(3).padStart(6, '0')
  return m ? `${m}:${s}` : s
}
