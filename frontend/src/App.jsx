import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import ChatWidget from './components/ChatWidget'
import Navbar from './components/Navbar'
import Calendar from './pages/Calendar'
import Home from './pages/Home'
import Results from './pages/Results'
import Standings from './pages/Standings'

export default function App() {
  return (
    <BrowserRouter>
      <Navbar />
      {/* pb-24: room to scroll the last content above the floating chat button */}
      <main className="mx-auto max-w-6xl px-4 pt-8 pb-24">
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/calendar" element={<Calendar />} />
          <Route path="/standings" element={<Standings />} />
          <Route path="/results/:year?/:round?" element={<Results />} />
          {/* The chat moved into the floating button; keep old links working */}
          <Route path="/chat" element={<Navigate to="/" replace state={{ openChat: true }} />} />
        </Routes>
      </main>
      <ChatWidget />
    </BrowserRouter>
  )
}
