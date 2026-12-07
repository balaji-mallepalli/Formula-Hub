import { NavLink } from 'react-router-dom'

// On phones "Home" is hidden: the F1 HUB logo already links home
const links = [
  { to: '/', label: 'Home', desktopOnly: true },
  { to: '/calendar', label: 'Calendar' },
  { to: '/standings', label: 'Standings' },
  { to: '/results', label: 'Results' },
  { to: '/chat', label: 'Ask AI' },
]

export default function Navbar() {
  return (
    <header className="border-b border-f1-line bg-f1-dark/90 backdrop-blur sticky top-0 z-10">
      {/* Phones: logo on top, links on a full-width row below. Wider: one row. */}
      <nav className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-8 gap-y-2 px-4 py-3">
        <NavLink to="/" className="whitespace-nowrap text-2xl font-black italic tracking-tight">
          <span className="text-f1-red">F1</span> HUB
        </NavLink>
        <ul className="flex w-full justify-between gap-6 text-xs font-semibold uppercase tracking-wider sm:w-auto sm:justify-start sm:text-sm">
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
