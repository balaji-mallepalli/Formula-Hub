import { CURRENT_YEAR } from './time'

// Links to driver and team pages, opened at the season they were seen in
// (no ?season= for this season, the pages' default)
const seasonQuery = (year) => (!year || Number(year) === CURRENT_YEAR ? '' : `?season=${year}`)

export const driverPath = (id, year) => `/drivers/${id}${seasonQuery(year)}`
export const teamPath = (id, year) => `/teams/${id}${seasonQuery(year)}`
