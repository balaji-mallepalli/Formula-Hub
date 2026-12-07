import { CircleAlert, Search, Table2, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { streamChat } from '../api'
import Answer from './Answer'

const STARTERS = [
  'Who won the last race?',
  'Can anyone still catch the championship leader?',
  'How many points does the winner of a sprint get?',
  'What is the minimum weight of a 2026 F1 car?',
]

// The conversation is kept for the browser tab's session, so a page reload doesn't lose it
const STORAGE_KEY = 'f1hub-chat'

function loadMessages() {
  try {
    return JSON.parse(sessionStorage.getItem(STORAGE_KEY)) ?? []
  } catch {
    return []
  }
}

/** The chat itself: messages, starter questions and the input box.
 *  Lives inside the floating ChatWidget; `open` says whether it is on screen. */
export default function ChatPanel({ open, onClose }) {
  // Each message: { role: "user" | "assistant", content, steps?, sources?, error?, streaming? }
  const [messages, setMessages] = useState(loadMessages)
  const [input, setInput] = useState('')
  const busy = messages.at(-1)?.streaming
  const scrollRef = useRef(null)
  const inputRef = useRef(null)

  // Keep the newest message in view (scrolling the panel only, never the page)
  useEffect(() => {
    const box = scrollRef.current
    if (open && box) box.scrollTop = box.scrollHeight
  }, [messages, open])

  useEffect(() => {
    if (open) inputRef.current?.focus()
  }, [open])

  // Save finished conversations
  useEffect(() => {
    if (!busy) sessionStorage.setItem(STORAGE_KEY, JSON.stringify(messages))
  }, [messages, busy])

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
    setMessages((msgs) => [
      ...msgs,
      { role: 'user', content: question },
      { role: 'assistant', content: '', steps: [], sources: [], streaming: true },
    ])

    try {
      await streamChat(question, history, {
        onTool: (step) => updateLast((m) => ({ steps: [...m.steps, step] })),
        onSources: (sources) => updateLast(() => ({ sources })),
        onToken: (text) => updateLast((m) => ({ content: m.content + text })),
      })
      updateLast(() => ({ streaming: false }))
    } catch (e) {
      updateLast(() => ({ streaming: false, error: e.message }))
    }
    inputRef.current?.focus()
  }

  return (
    <div className="flex h-full flex-col">
      <header className="flex items-center gap-3 border-b border-f1-line px-4 py-3">
        <h2 className="text-lg font-semibold">Ask F1 Hub</h2>
        {messages.length > 0 && (
          <button
            onClick={() => setMessages([])}
            disabled={busy}
            className="ml-auto rounded px-2 py-1 text-sm text-gray-400 transition-colors hover:text-white disabled:opacity-40"
          >
            New chat
          </button>
        )}
        <button
          onClick={onClose}
          aria-label="Close chat"
          className={`rounded p-1 text-gray-400 transition-colors hover:text-white ${
            messages.length ? '' : 'ml-auto'
          }`}
        >
          <X size={18} strokeWidth={1.75} aria-hidden="true" />
        </button>
      </header>

      <div ref={scrollRef} className="flex-1 space-y-4 overflow-y-auto px-4 py-4">
        {messages.length === 0 ? (
          <Welcome onPick={ask} />
        ) : (
          messages.map((m, i) => <Message key={i} message={m} />)
        )}
      </div>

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
          <button
            type="submit"
            disabled={busy || !input.trim()}
            className="rounded-lg bg-f1-red px-3 py-1.5 text-sm font-semibold transition-colors hover:bg-red-700 disabled:opacity-40"
          >
            Ask
          </button>
        </form>
        <p className="mt-2 text-center text-[11px] text-gray-500">
          Uses the FIA 2026 regulations and live results data, and can still be wrong.
        </p>
      </div>
    </div>
  )
}

function Welcome({ onPick }) {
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
