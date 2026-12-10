import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import ChatWidget from './components/ChatWidget'
import Navbar from './components/Navbar'
import ProtectedRoute from './components/ProtectedRoute'
import { AuthProvider } from './context/AuthContext'
import Account from './pages/Account'
import Calendar from './pages/Calendar'
import Driver from './pages/Driver'
import Drivers from './pages/Drivers'
import Home from './pages/Home'
import Login from './pages/Login'
import Predict from './pages/Predict'
import Register from './pages/Register'
import Results from './pages/Results'
import Standings from './pages/Standings'
import Team from './pages/Team'

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Navbar />
        <main className="mx-auto max-w-6xl px-4 pt-8 pb-12">
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/calendar" element={<Calendar />} />
            <Route path="/standings" element={<Standings />} />
            <Route path="/drivers" element={<Drivers />} />
            <Route path="/drivers/:id" element={<Driver />} />
            <Route path="/teams/:id" element={<Team />} />
            <Route path="/results/:year?/:round?" element={<Results />} />
            <Route path="/predict/:year?/:round?" element={<Predict />} />
            <Route path="/login" element={<Login />} />
            <Route path="/register" element={<Register />} />
            <Route
              path="/account"
              element={
                <ProtectedRoute>
                  <Account />
                </ProtectedRoute>
              }
            />
            {/* The chat moved into the floating button; keep old links working */}
            <Route path="/chat" element={<Navigate to="/" replace state={{ openChat: true }} />} />
          </Routes>
        </main>
        {/* pb-28: room to scroll the footer above the floating chat button */}
        <footer className="mx-auto max-w-6xl border-t border-f1-line px-4 pt-6 pb-28 text-xs text-gray-500">
          Formula Hub is an unofficial fan site, not associated with Formula 1. Driver photos and team
          logos belong to their owners. Data from Jolpica and OpenF1.
        </footer>
        <ChatWidget />
      </AuthProvider>
    </BrowserRouter>
  )
}
