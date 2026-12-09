import { useEffect, useState } from 'react'

/** Loads data for `key` with `load()`, again whenever the key changes.
 *  Returns { data } or { error } for the current key, or { loading, previous }
 *  (the last key's data, to keep on screen dimmed) while it loads. */
export function useKeyedFetch(key, load) {
  const [state, setState] = useState({ key: null })
  useEffect(() => {
    let current = true
    load()
      .then((data) => current && setState({ key, data }))
      .catch((error) => current && setState({ key, error }))
    return () => {
      current = false
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key])
  return state.key === key ? state : { loading: true, previous: state.data }
}
