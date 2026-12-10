import { ArrowLeft, CircleAlert, History, Search, Square, Table2, Trash2, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { createChat, deleteChat, getChat, listChats, streamChat, updateChat } from '../api'
import { useAuth } from '../context/AuthContext'
import { formatDate } from '../utils/time'
import Answer from './Answer'

const STARTERS = [
  'Who won the last race?',
  'Can anyone still catch the championship leader?',
  'How many points does the winner of a sprint get?',
  'What is the minimum weight of a 2026 F1 car?',
]

// The conversation is kept for the browser tab's session, so a page reload doesn't lose it.
// Signed-in users' chats are also saved to their account (CHAT_ID_KEY: which saved chat this is).
const STORAGE_KEY = 'f1hub-chat'
const CHAT_ID_KEY = 'f1hub-chat-id'

function loadMessages() {
  try {
    return JSON.parse(sessionStorage.getItem(STORAGE_KEY)) ?? []
  } catch {
    return []
  }
}

const loadChatId = () => Number(sessionStorage.getItem(CHAT_ID_KEY)) || null

/** The chat itself: messages, starter questions and the input box.
 *  Lives inside the floating ChatWidget; `open` says whether it is on screen. */
export default function ChatPanel({ open, onClose }) {
  // Each message: { role: "user" | "assistant", content, steps?, sources?, error?, streaming? }
  const [messages, setMessages] = useState(loadMessages)
  const [input, setInput] = useState('')
  const [chatId, setChatId] = useState(loadChatId)
  const [showHistory, setShowHistory] = useState(false)
  const [saveFailed, setSaveFailed] = useState(false)
  const { user, loading: authLoading } = useAuth()
  const busy = messages.at(-1)?.streaming
  const scrollRef = useRef(null)
  const inputRef = useRef(null)
  const lastSaved = useRef(null) // the messages as last saved, to skip saves that change nothing
  const saving = useRef(Promise.resolve()) // saves run one after another
  const answering = useRef(null) // the AbortController of the answer streaming in, if any

  // Stop: end the answer early, keeping what has arrived
  const stop = () => answering.current?.abort()
  // Drop the answer streaming in, when the conversation it belongs to is replaced
  const discard = () => {
    const controller = answering.current
    answering.current = null
    controller?.abort()
  }

  useEffect(() => {
    const current = answering
    return () => current.current?.abort()
  }, [])

  // Keep the newest message in view (scrolling the panel only, never the page)
  useEffect(() => {
    const box = scrollRef.current
    if (open && box) box.scrollTop = box.scrollHeight
  }, [messages, open])

  useEffect(() => {
    if (open) inputRef.current?.focus()
  }, [open])

  // Save finished conversations: for the tab's session, and to the account when signed in.
  // A guest's conversation is saved to the account too once they sign in.
  useEffect(() => {
    if (busy) return
    const json = JSON.stringify(messages)
    sessionStorage.setItem(STORAGE_KEY, json)
    if (!user || !messages.length || json === lastSaved.current) return
    lastSaved.current = json
    saving.current = saving.current.then(async () => {
      try {
        if (chatId) {
          await updateChat(chatId, messages)
        } else {
          const chat = await createChat(messages)
          setChatId(chat.id)
        }
        setSaveFailed(false)
      } catch (e) {
        if (e.status === 404) setChatId(null) // deleted elsewhere: saved as a new chat next time
        lastSaved.current = null
        setSaveFailed(true)
      }
    })
  }, [messages, busy, user, chatId])

  useEffect(() => {
    if (chatId) sessionStorage.setItem(CHAT_ID_KEY, chatId)
    else sessionStorage.removeItem(CHAT_ID_KEY)
  }, [chatId])

  // Signing out clears the chat, so the next person on this computer doesn't see it
  const signedInAs = useRef(null)
  useEffect(() => {
    if (authLoading) return
    if (signedInAs.current && !user) {
      discard()
      setMessages([])
      setChatId(null)
      setShowHistory(false)
      setSaveFailed(false)
    }
    signedInAs.current = user?.id ?? null
  }, [user, authLoading])

  function newChat() {
    discard()
    setMessages([])
    setChatId(null)
    setShowHistory(false)
    setSaveFailed(false)
    inputRef.current?.focus()
  }

  async function openChat(id) {
    const chat = await getChat(id)
    discard()
    lastSaved.current = JSON.stringify(chat.messages)
    setMessages(chat.messages)
    setChatId(chat.id)
    setShowHistory(false)
    setSaveFailed(false)
  }

  // Update the last (assistant) message while its answer streams in
  const updateLast = (change) =>
    setMessages((msgs) => [...msgs.slice(0, -1), { ...msgs.at(-1), ...change(msgs.at(-1)) }])

  async function ask(question) {
    question = question.trim()
    if (!question || busy) return
    // Earlier turns give the model context for follow-up questions
    const history = messages
      .filter((m) => !m.error)
      .map(({ role, content }) => ({ role, content }))

    setInput('')
    setShowHistory(false)
    setMessages((msgs) => [
      ...msgs,
      { role: 'user', content: question },
      { role: 'assistant', content: '', steps: [], sources: [], streaming: true },
    ])

    const controller = new AbortController()
    answering.current = controller
    let error = null
    try {
      await streamChat(
        question,
        history,
        {
          onTool: (step) => updateLast((m) => ({ steps: [...m.steps, step] })),
          onSources: (sources) => updateLast(() => ({ sources })),
          onToken: (text) => updateLast((m) => ({ content: m.content + text })),
        },
        { signal: controller.signal },
      )
    } catch (e) {
      error = e.name === 'AbortError' ? 'Stopped.' : e.message
    }
    // Discarded: the conversation was replaced, so this answer has nowhere to go
    if (answering.current !== controller) return
    answering.current = null
    updateLast(() => (error ? { streaming: false, error } : { streaming: false }))
    inputRef.current?.focus()
  }

  return (
    <div className="flex h-full flex-col">
      <header className="flex items-center gap-1 border-b border-f1-line px-4 py-3">
        {showHistory ? (
          <>
            <button
              onClick={() => setShowHistory(false)}
              aria-label="Back to the chat"
              className="-ml-1 rounded p-1 text-gray-400 transition-colors hover:text-white"
            >
              <ArrowLeft size={18} strokeWidth={1.75} aria-hidden="true" />
            </button>
            <h2 className="ml-1 text-lg font-semibold">Your chats</h2>
          </>
        ) : (
          <h2 className="text-lg font-semibold">Ask Formula Hub</h2>
        )}
        <div className="ml-auto flex items-center gap-1">
          {(messages.length > 0 || showHistory) && (
            <button
              onClick={newChat}
              className="rounded px-2 py-1 text-sm text-gray-400 transition-colors hover:text-white disabled:opacity-40"
            >
              New chat
            </button>
          )}
          {user && !showHistory && (
            <button
              onClick={() => setShowHistory(true)}
              aria-label="Your chats"
              title="Your chats"
              className="rounded p-1 text-gray-400 transition-colors hover:text-white disabled:opacity-40"
            >
              <History size={18} strokeWidth={1.75} aria-hidden="true" />
            </button>
          )}
          <button
            onClick={onClose}
            aria-label="Close chat"
            className="rounded p-1 text-gray-400 transition-colors hover:text-white"
          >
            <X size={18} strokeWidth={1.75} aria-hidden="true" />
          </button>
        </div>
      </header>

      {showHistory ? (
        <ChatHistory
          current={chatId}
          onOpen={openChat}
          onDeleted={(id) => {
            // Deleting the open chat empties it, but the list stays open
            if (id === chatId) {
              discard()
              setMessages([])
              setChatId(null)
            }
          }}
        />
      ) : (
        <div ref={scrollRef} className="flex-1 space-y-4 overflow-y-auto px-4 py-4">
          {messages.length === 0 ? (
            <Welcome onPick={ask} signedIn={Boolean(user)} />
          ) : (
            messages.map((m, i) => <Message key={i} message={m} />)
          )}
          {saveFailed && <p className="text-center text-xs text-gray-500">This chat couldn't be saved to your account.</p>}
        </div>
      )}

      <div className="border-t border-f1-line p-3">
        <form
          onSubmit={(e) => {
            e.preventDefault()
            ask(input)
          }}
          className="flex items-end gap-2 rounded-xl border border-f1-line bg-f1-dark p-1.5 focus-within:border-gray-500"
        >
          <textarea
            ref={inputRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              // Enter sends, Shift+Enter adds a new line
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault()
                ask(input)
              }
            }}
            rows={1}
            maxLength={1000}
            placeholder="Ask about F1 rules, results or standings…"
            className="field-sizing-content max-h-32 flex-1 resize-none bg-transparent px-2 py-1.5 text-sm outline-none placeholder:text-gray-500"
          />
          {busy ? (
            // Separate keys, so Ask's red doesn't fade into Stop
            <button
              key="stop"
              type="button"
              onClick={stop}
              className="flex items-center gap-1.5 rounded-lg bg-white/10 px-3 py-1.5 text-sm font-semibold transition-colors hover:bg-white/20"
            >
              <Square size={12} strokeWidth={2} fill="currentColor" aria-hidden="true" />
              Stop
            </button>
          ) : (
            <button
              key="ask"
              type="submit"
              disabled={!input.trim()}
              className="rounded-lg bg-f1-red px-3 py-1.5 text-sm font-semibold transition-colors hover:bg-red-700 disabled:opacity-40"
            >
              Ask
            </button>
          )}
        </form>
        <p className="mt-2 text-center text-[11px] text-gray-500">
          Uses the FIA 2026 regulations and live results data, and can still be wrong.
        </p>
      </div>
    </div>
  )
}

function Welcome({ onPick, signedIn }) {
  return (
    <div className="py-2">
      <p className="text-sm text-gray-400">
        Rules, results, standings and title maths, answered from the official FIA regulations and
        live championship data. Try one:
      </p>
      <div className="mt-4 grid gap-2">
        {STARTERS.map((q) => (
          <button
            key={q}
            onClick={() => onPick(q)}
            className="rounded-lg border border-f1-line bg-f1-dark px-3 py-2.5 text-left text-sm font-semibold hover:border-f1-red"
          >
            {q}
          </button>
        ))}
      </div>
      {!signedIn && <p className="mt-4 text-xs text-gray-500">Sign in to keep your chats between visits.</p>}
    </div>
  )
}

/** The signed-in user's saved chats, newest first. */
function ChatHistory({ current, onOpen, onDeleted }) {
  const [chats, setChats] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    listChats().then(setChats).catch(setError)
  }, [])

  async function remove(id) {
    try {
      await deleteChat(id)
      setChats((list) => list.filter((c) => c.id !== id))
      onDeleted(id)
    } catch (e) {
      setError(e)
    }
  }

  return (
    <div className="flex-1 overflow-y-auto px-2 py-2">
      {error ? (
        <p className="px-2 py-4 text-sm text-f1-red">{error.message}</p>
      ) : !chats ? (
        <p className="animate-pulse px-2 py-4 text-sm text-gray-400">Loading…</p>
      ) : chats.length === 0 ? (
        <p className="px-2 py-4 text-sm text-gray-400">
          No saved chats yet. Conversations are saved here after each answer.
        </p>
      ) : (
        <ul className="space-y-0.5">
          {chats.map((c) => (
            <li
              key={c.id}
              className={`group flex items-center rounded-lg transition-colors hover:bg-white/5 ${
                c.id === current ? 'bg-white/10' : ''
              }`}
            >
              <button
                onClick={() => onOpen(c.id).catch(setError)}
                aria-current={c.id === current ? 'true' : undefined}
                className="min-w-0 flex-1 px-3 py-2 text-left"
              >
                <span className="block truncate text-sm font-medium">{c.title}</span>
                <span className="block text-xs text-gray-500">{formatDate(c.updated_at)}</span>
              </button>
              <button
                onClick={() => remove(c.id)}
                aria-label={`Delete "${c.title}"`}
                title="Delete"
                className="mr-1 rounded p-1.5 text-gray-500 transition-colors hover:text-f1-red"
              >
                <Trash2 size={15} strokeWidth={1.75} aria-hidden="true" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

function Message({ message: m }) {
  if (m.role === 'user') {
    return (
      <div className="flex justify-end">
        <p className="max-w-[85%] whitespace-pre-wrap rounded-2xl rounded-br-sm bg-f1-red px-3.5 py-2 text-sm">
          {m.content}
        </p>
      </div>
    )
  }

  return (
    <div className="rounded-2xl rounded-bl-sm border border-f1-line bg-f1-dark px-4 py-3 text-sm leading-relaxed">
      {/* The lookups the assistant made, e.g. "Checked 2026 driver standings" */}
      {m.steps?.length > 0 && (
        <ul className="mb-3 space-y-1 border-b border-f1-line pb-3 text-xs text-gray-400">
          {m.steps.map((s, i) => (
            <li key={i} className="flex items-center gap-2">
              {s.name === 'search_regulations' ? (
                <Search size={14} strokeWidth={1.75} aria-hidden="true" />
              ) : (
                <Table2 size={14} strokeWidth={1.75} aria-hidden="true" />
              )}
              {s.label}
            </li>
          ))}
        </ul>
      )}
      {m.content ? (
        <Answer text={m.content} sources={m.sources} />
      ) : (
        m.streaming && <p className="animate-pulse text-gray-400">Thinking…</p>
      )}
      {m.error && (
        <p className="mt-2 flex items-start gap-2 text-f1-red">
          <CircleAlert size={16} strokeWidth={1.75} className="mt-0.5 shrink-0" aria-hidden="true" />
          {m.error}
        </p>
      )}

      {!m.streaming && m.sources?.length > 0 && (
        <details className="mt-3 border-t border-f1-line pt-2 text-xs">
          <summary className="cursor-pointer text-gray-400">
            Sources ({m.sources.length})
          </summary>
          <ul className="mt-2 space-y-1">
            {m.sources.map((s, i) => (
              // One long article can be split into several chunks on the same page,
              // so article + page alone isn't unique
              <li key={`${s.article}-${s.page}-${i}`}>
                <a href={s.url} target="_blank" rel="noreferrer" className="hover:text-f1-red">
                  <span className="font-semibold">{s.article}</span> {s.heading}{' '}
                  <span className="text-gray-500">
                    ({s.section}, p.{s.page})
                  </span>
                </a>
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  )
}
