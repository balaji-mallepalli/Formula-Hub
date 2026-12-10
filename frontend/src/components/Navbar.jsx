import { UserRound } from 'lucide-react'
import { NavLink } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

// On phones "Home" is hidden: the Formula Hub logo already links home
const links = [
  { to: '/', label: 'Home', desktopOnly: true },
  { to: '/calendar', label: 'Calendar' },
  { to: '/standings', label: 'Standings' },
  { to: '/drivers', label: 'Drivers' },
  { to: '/results', label: 'Results' },
  { to: '/predict', label: 'Predict' },
]

export default function Navbar() {
  const { user, loading } = useAuth()
  return (
    <header className="border-b border-f1-line bg-f1-dark/90 backdrop-blur sticky top-0 z-10">
      {/* Phones: logo on top, links on a full-width row below. Wider: one row. */}
      <nav className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-8 gap-y-2 px-4 py-3">
        <NavLink to="/" className="whitespace-nowrap text-2xl font-black italic tracking-tight">
          <span className="text-f1-red">FORMULA</span> HUB
        </NavLink>
        {/* Phones: in the logo row. Wider: at the far right. */}
        <div className="ml-auto text-sm font-medium sm:order-last">
          {loading ? null : user ? (
            <NavLink
              to="/account"
              aria-label="Your account"
              className={({ isActive }) =>
                `flex items-center gap-1.5 transition-colors ${isActive ? 'text-white' : 'text-gray-400 hover:text-white'}`
              }
            >
              <UserRound size={18} strokeWidth={1.75} aria-hidden="true" />
              <span className="max-w-32 truncate max-sm:hidden">{user.name}</span>
            </NavLink>
          ) : (
            <NavLink to="/login" className="rounded-md border border-f1-line px-3 py-1 transition-colors hover:border-gray-500">
              Sign in
            </NavLink>
          )}
        </div>
        <ul className="flex w-full justify-between gap-3 text-sm font-medium sm:w-auto sm:justify-start sm:gap-6">
          {links.map(({ to, label, desktopOnly }) => (
            <li key={to} className={desktopOnly ? 'max-sm:hidden' : ''}>
              <NavLink
                to={to}
                end={to === '/'} // "/results/2025/3" should still highlight Results
                className={({ isActive }) =>
                  `whitespace-nowrap border-b-2 pb-1 transition-colors ${
                    isActive
                      ? 'border-f1-red text-white'
                      : 'border-transparent text-gray-400 hover:text-white'
                  }`
                }
              >
                {label}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
    </header>
  )
}
