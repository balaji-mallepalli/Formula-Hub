import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import ChatPanel from './ChatPanel'

/** Floating "Ask AI" button on every page, opening the chat in a panel.
 *  The panel stays mounted while closed, so the conversation (and an answer
 *  still streaming in) survives closing it and moving between pages. */
export default function ChatWidget() {
  const location = useLocation()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)

  // Old /chat links redirect to the home page with { openChat: true }: open the
  // panel once for that navigation (state adjusted during render, as React advises)
  const openRequest = location.state?.openChat ? location.key : null
  const [handledRequest, setHandledRequest] = useState(null)
  if (openRequest && openRequest !== handledRequest) {
    setHandledRequest(openRequest)
    setOpen(true)
  }
  // ...then drop the flag from history, so a reload or Back doesn't reopen it
  useEffect(() => {
    if (openRequest) navigate(location.pathname + location.search, { replace: true })
  }, [openRequest, location.pathname, location.search, navigate])

  // Escape closes the panel
  useEffect(() => {
    if (!open) return
    const onKey = (e) => e.key === 'Escape' && setOpen(false)
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open])

  return (
    <>
      <section
        aria-label="Ask F1 Hub chat"
        aria-hidden={!open}
        inert={!open}
        className={`fixed z-40 border-f1-line bg-f1-panel shadow-2xl transition duration-200
          max-sm:inset-0
          sm:right-6 sm:bottom-24 sm:h-[min(40rem,calc(100vh-8rem))] sm:w-[26rem] sm:rounded-xl sm:border
          ${open ? 'translate-y-0 opacity-100' : 'pointer-events-none translate-y-4 opacity-0'}`}
      >
        <ChatPanel open={open} onClose={() => setOpen(false)} />
      </section>

      <button
        onClick={() => setOpen((o) => !o)}
        aria-label={open ? 'Close chat' : 'Ask AI'}
        aria-expanded={open}
        className={`fixed right-5 bottom-5 z-40 flex items-center gap-2 rounded-full bg-f1-red py-3 pr-5 pl-4 font-bold uppercase tracking-wider shadow-lg shadow-black/40 transition hover:bg-red-700 sm:right-6 sm:bottom-6 ${
          open ? 'max-sm:hidden' : '' // on phones the panel is full screen and has its own ×
        }`}
      >
        {open ? (
          <span className="text-xl leading-none">×</span>
        ) : (
          <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth={2} aria-hidden="true">
            <path strokeLinejoin="round" d="M4 5h16v11H9l-5 4V5z" />
          </svg>
        )}
        <span className="text-sm">{open ? 'Close' : 'Ask AI'}</span>
      </button>
    </>
  )
}
