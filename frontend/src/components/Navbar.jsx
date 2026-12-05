import { NavLink } from 'react-router-dom'

const links = [
  { to: '/', label: 'Home' },
  { to: '/calendar', label: 'Calendar' },
  { to: '/standings', label: 'Standings' },
  { to: '/results', label: 'Results' },
  { to: '/chat', label: 'Ask AI' },
]

export default function Navbar() {
  return (
    <header className="border-b border-f1-line bg-f1-dark/90 backdrop-blur sticky top-0 z-10">
      <nav className="mx-auto flex max-w-6xl items-center gap-8 px-4 py-3">
        <NavLink to="/" className="text-2xl font-black italic tracking-tight">
          <span className="text-f1-red">F1</span> HUB
        </NavLink>
        <ul className="flex gap-6 text-sm font-semibold uppercase tracking-wider">
          {links.map(({ to, label }) => (
            <li key={to}>
              <NavLink
                to={to}
                end={to === '/'} // "/results/2025/3" should still highlight Results
                className={({ isActive }) =>
                  `border-b-2 pb-1 transition-colors ${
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
