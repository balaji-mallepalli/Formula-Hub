import { createContext, useContext, useEffect, useState } from 'react'
import * as api from '../api'

const AuthContext = createContext(null)

/** Who is signed in, for the whole app (same idea as SpendWise's AuthContext).
 *  The token lives in localStorage; on load it's checked with /auth/me. */
export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  // Only "loading" while a saved token is being checked
  const [loading, setLoading] = useState(() => Boolean(api.getToken()))

  useEffect(() => {
    if (!api.getToken()) return
    api
      .getMe()
      .then(setUser)
      .catch(() => api.setToken(null))
      .finally(() => setLoading(false))
  }, [])

  // The backend stopped accepting the token (expired after 24 h)
  useEffect(() => {
    const signedOut = () => setUser(null)
    window.addEventListener(api.SIGNED_OUT_EVENT, signedOut)
    return () => window.removeEventListener(api.SIGNED_OUT_EVENT, signedOut)
  }, [])

  const signedIn = ({ access_token, user }) => {
    api.setToken(access_token)
    setUser(user)
    return user
  }

  const value = {
    user,
    loading,
    login: async (email, password) => signedIn(await api.login(email, password)),
    register: async (name, email, password) => signedIn(await api.register(name, email, password)),
    loginWithGoogle: async (accessToken) => signedIn(await api.googleSignIn(accessToken)),
    logout: () => {
      api.setToken(null)
      setUser(null)
    },
    updateProfile: async (changes) => {
      const updated = await api.updateMe(changes)
      setUser(updated)
      return updated
    },
  }
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export const useAuth = () => useContext(AuthContext)
