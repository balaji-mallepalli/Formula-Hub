// Jolpica's positionText for a car that wasn't classified
const UNCLASSIFIED = {
  R: 'DNF', // retired
  D: 'DSQ', // disqualified
  E: 'EX', // excluded
  W: 'DNS', // withdrew
  F: 'DNQ', // failed to qualify
  N: 'NC', // not classified
}

/** A finishing position as shown in tables: "4", or "DNF", "DSQ"... */
export const finishLabel = (positionText) =>
  positionText == null ? '–' : (UNCLASSIFIED[positionText] ?? positionText)

export const isClassified = (positionText) => /^\d+$/.test(positionText ?? '')

/** "1st", "2nd", "3rd", "11th", "22nd"... */
export function ordinal(n) {
  const v = Number(n)
  if (!Number.isInteger(v) || v < 1) return String(n)
  const teen = v % 100 >= 11 && v % 100 <= 13
  const suffix = teen ? 'th' : ({ 1: 'st', 2: 'nd', 3: 'rd' }[v % 10] ?? 'th')
  return `${v}${suffix}`
}

/** Points without a needless ".0": 25, 7.5 */
export const formatPoints = (p) => (p == null ? '–' : Number.isInteger(p) ? String(p) : p.toFixed(1))

/** Whole years between an ISO date of birth and today */
export function ageOn(dateOfBirth, today = new Date()) {
  const born = new Date(dateOfBirth)
  let age = today.getFullYear() - born.getFullYear()
  const birthdayPassed =
    today.getMonth() > born.getMonth() || (today.getMonth() === born.getMonth() && today.getDate() >= born.getDate())
  if (!birthdayPassed) age -= 1
  return age
}
