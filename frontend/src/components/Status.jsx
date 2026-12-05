// Shared loading / error box for pages that fetch data.
// `error` is the Error thrown by api.js (it may carry an HTTP `status`).
export default function Status({ loading, error }) {
  if (loading) {
    return <p className="animate-pulse py-16 text-center text-gray-400">Loading…</p>
  }
  if (error) {
    // No status = network failure; 502 = the Vite proxy couldn't reach the backend.
    // Other errors (e.g. 503 "OpenF1 is locked") come from a running backend.
    const serverDown = !error.status || error.status === 502
    return (
      <div className="rounded-lg border border-f1-red/50 bg-f1-red/10 p-6 text-center">
        <p className="font-semibold">{error.message}</p>
        {serverDown && (
          <p className="mt-1 text-sm text-gray-400">
            Backend not running? Start uvicorn on port 8000.
          </p>
        )}
      </div>
    )
  }
  return null
}
