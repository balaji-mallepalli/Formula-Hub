import { afterEach, describe, expect, it, vi } from 'vitest'
import { errorMessage, parseEvents, streamChat } from './api'

describe('errorMessage', () => {
  it('passes plain messages through', () => {
    expect(errorMessage('Wrong email or password.', 401)).toBe('Wrong email or password.')
  })

  it('shows the first validation problem as a sentence', () => {
    const detail = [{ loc: ['body', 'email'], msg: 'value is not a valid email address: The domain is reserved' }]
    expect(errorMessage(detail, 422)).toBe('Value is not a valid email address: The domain is reserved.')
    expect(errorMessage([{ msg: 'Value error, Pick three drivers.' }], 422)).toBe('Pick three drivers.')
  })

  it('falls back to the status code', () => {
    expect(errorMessage(undefined, 500)).toBe('Request failed (500)')
    expect(errorMessage([], 422)).toBe('Request failed (422)')
  })
})

describe('parseEvents', () => {
  it('reads several events from one buffer', () => {
    const buffer =
      'event: tool\ndata: {"name": "search_regulations", "label": "Searched the rules"}\n\n' +
      'event: token\ndata: "Hello"\n\n' +
      'event: done\ndata: {}\n\n'
    expect(parseEvents(buffer)).toEqual({
      events: [
        { event: 'tool', data: { name: 'search_regulations', label: 'Searched the rules' } },
        { event: 'token', data: 'Hello' },
        { event: 'done', data: {} },
      ],
      rest: '',
    })
  })

  it('keeps an event split across two chunks until it is complete', () => {
    const first = parseEvents('event: token\ndata: "Hel')
    expect(first).toEqual({ events: [], rest: 'event: token\ndata: "Hel' })

    const second = parseEvents(first.rest + 'lo"\n\nevent: tok')
    expect(second).toEqual({ events: [{ event: 'token', data: 'Hello' }], rest: 'event: tok' })
  })

  it('reads JSON data with escaped newlines', () => {
    // The backend sends JSON, so a newline inside the text arrives as the two characters \n
    const { events } = parseEvents('event: token\ndata: "Line one\\n\\nLine two"\n\n')
    expect(events).toEqual([{ event: 'token', data: 'Line one\n\nLine two' }])
  })
})

describe('streamChat', () => {
  // A fetch whose answer sends `chunks`, then stays open until it is aborted
  function stallingFetch(chunks) {
    return vi.fn(async (_url, { signal }) => {
      const body = new ReadableStream({
        start(controller) {
          for (const chunk of chunks) controller.enqueue(new TextEncoder().encode(chunk))
          signal.addEventListener('abort', () => controller.error(new DOMException('Aborted', 'AbortError')))
        },
      })
      return new Response(body, { status: 200 })
    })
  }
  const handlers = () => ({ onTool: vi.fn(), onSources: vi.fn(), onToken: vi.fn() })

  afterEach(() => {
    vi.unstubAllGlobals()
    vi.useRealTimers()
  })

  it('stops with an AbortError when the caller aborts', async () => {
    vi.stubGlobal('fetch', stallingFetch(['event: token\ndata: "Hi"\n\n']))
    const on = handlers()
    const controller = new AbortController()
    const answer = streamChat('Q', [], on, { signal: controller.signal })
    await vi.waitFor(() => expect(on.onToken).toHaveBeenCalledWith('Hi'))
    controller.abort()
    await expect(answer).rejects.toMatchObject({ name: 'AbortError' })
  })

  it('gives up when nothing arrives for 90 seconds', async () => {
    vi.useFakeTimers()
    vi.stubGlobal('fetch', stallingFetch([]))
    const answer = streamChat('Q', [], handlers())
    const failed = expect(answer).rejects.toThrow('No answer from the server. Try again.')
    await vi.advanceTimersByTimeAsync(90_000)
    await failed
  })

  it('shows the server message of a refused request', async () => {
    const detail = 'Too many questions. Try again in a minute.'
    vi.stubGlobal('fetch', vi.fn(async () => Response.json({ detail }, { status: 429 })))
    await expect(streamChat('Q', [], handlers())).rejects.toMatchObject({ message: detail, status: 429 })
  })
})
