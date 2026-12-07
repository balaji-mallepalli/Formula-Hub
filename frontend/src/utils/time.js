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

export const formatLocal = (iso) => dateTimeFormat.format(new Date(iso))
export const formatDate = (iso) => dateFormat.format(new Date(iso))
export const CURRENT_YEAR = new Date().getFullYear()
export const isPast =(iso) => new Date(iso) <= new Date()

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
  const m = Math.floor(seconds / 60)
  const s = (seconds - m * 60).toFixed(3).padStart(6, '0')
  return m ? `${m}:${s}` : s
}
