import { useEffect, useState } from 'react'
import LoginPage from './features/auth/LoginPage'
import SetupPage from './features/auth/SetupPage'
import GroupsPage from './features/groups/GroupsPage'
import { ApiError, api, errorMessage, type User } from './lib/api'

type LoginState =
  | { status: 'checking' }
  | { status: 'logged-out' }
  | { status: 'setting-up' }
  | { status: 'logged-in'; user: User }
  | { status: 'failed'; message: string }

export default function App() {
  const [login, setLogin] = useState<LoginState>({ status: 'checking' })

  useEffect(() => {
    let isCurrent = true

    api<User>('/auth/me')
      .then((user): LoginState => ({ status: 'logged-in', user }))
      .catch((error: unknown): LoginState => {
        if (error instanceof ApiError && error.status === 401) return { status: 'logged-out' }
        return { status: 'failed', message: errorMessage(error) }
      })
      .then((result) => {
        if (isCurrent) setLogin(result)
      })

    return () => {
      isCurrent = false
    }
  }, [])

  switch (login.status) {
    case 'checking':
      return <Notice text="Loading..." />
    case 'failed':
      return <Notice text={login.message} />
    case 'logged-out':
      return (
        <LoginPage
          onLogin={(user) => setLogin({ status: 'logged-in', user })}
          onUseSetupCode={() => setLogin({ status: 'setting-up' })}
        />
      )
    case 'setting-up':
      return (
        <SetupPage
          onLogin={(user) => setLogin({ status: 'logged-in', user })}
          onBack={() => setLogin({ status: 'logged-out' })}
        />
      )
    case 'logged-in':
      return <HomePage user={login.user} onLogout={() => setLogin({ status: 'logged-out' })} />
  }
}

function Notice({ text }: { text: string }) {
  return (
    <main className="flex min-h-screen items-center justify-center bg-stone-100 p-6 text-stone-700">
      <p role="status">{text}</p>
    </main>
  )
}

function HomePage({ user, onLogout }: { user: User; onLogout: () => void }) {
  const [error, setError] = useState('')

  async function logOut() {
    setError('')
    try {
      await api<void>('/auth/logout', 'POST')
      onLogout()
    } catch {
      setError('Could not log out. You are still logged in, so please try again.')
    }
  }

  return (
    <div className="min-h-screen bg-stone-100 text-stone-900">
      <header className="border-b border-stone-200 bg-white">
        <div className="mx-auto flex max-w-5xl items-center justify-between gap-4 px-6 py-4">
          <p className="font-semibold">Chama and SACCO Management System</p>
          <button
            type="button"
            onClick={() => void logOut()}
            className="rounded-md border border-stone-400 px-3 py-1.5 text-sm font-medium hover:bg-stone-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-700"
          >
            Log out
          </button>
        </div>
      </header>

      <main className="mx-auto max-w-5xl px-6 py-10">
        {error && (
          <p role="alert" className="mb-4 text-sm font-medium text-red-700">
            {error}
          </p>
        )}
        <h1 className="text-2xl font-semibold">Welcome, {user.full_name}</h1>
        <p className="mt-2 text-stone-600">
          {user.phone}
          {user.is_system_admin && ' · System admin'}
        </p>
        <GroupsPage isSystemAdmin={user.is_system_admin} />
      </main>
    </div>
  )
}
