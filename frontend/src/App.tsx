import { useEffect, useState } from 'react'

type ApiStatus = 'checking' | 'online' | 'offline'

const STATUS_DISPLAY: Record<ApiStatus, { text: string; dot: string }> = {
  checking: { text: 'Checking the server...', dot: 'bg-stone-400' },
  online: { text: 'Server is running', dot: 'bg-emerald-600' },
  offline: { text: 'Server is not reachable', dot: 'bg-red-600' },
}

export default function App() {
  const [status, setStatus] = useState<ApiStatus>('checking')

  useEffect(() => {
    const controller = new AbortController()

    fetch('/api/health', { signal: controller.signal })
      .then((response) => setStatus(response.ok ? 'online' : 'offline'))
      .catch(() => {
        if (!controller.signal.aborted) setStatus('offline')
      })

    return () => controller.abort()
  }, [])

  const { text, dot } = STATUS_DISPLAY[status]

  return (
    <main className="flex min-h-screen items-center justify-center bg-stone-100 p-6 text-stone-900">
      <section className="w-full max-w-md rounded-lg border border-stone-200 bg-white p-8">
        <h1 className="text-2xl font-semibold">Chama and SACCO Management System</h1>
        <p className="mt-2 text-stone-600">
          Savings, loans and meetings for your group, in one place.
        </p>
        <p role="status" className="mt-6 flex items-center gap-2 text-sm font-medium">
          <span aria-hidden="true" className={`size-2.5 rounded-full ${dot}`} />
          {text}
        </p>
      </section>
    </main>
  )
}
