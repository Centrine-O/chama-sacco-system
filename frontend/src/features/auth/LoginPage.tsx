import { useState } from 'react'
import { ApiError, api, type User } from '../../lib/api'

const INPUT_STYLE =
  'mt-1 w-full rounded-md border border-stone-400 px-3 py-2 focus:border-emerald-700 focus:outline-2 focus:outline-emerald-700'

export default function LoginPage({ onLogin }: { onLogin: (user: User) => void }) {
  const [phone, setPhone] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)

  async function logIn() {
    setError('')
    setIsSubmitting(true)
    try {
      onLogin(await api<User>('/auth/login', 'POST', { phone, password }))
    } catch (caught) {
      setPassword('')
      setError(caught instanceof ApiError ? caught.message : 'Could not log in. Please try again.')
      setIsSubmitting(false)
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-stone-100 p-6 text-stone-900">
      <section className="w-full max-w-md rounded-lg border border-stone-200 bg-white p-8">
        <h1 className="text-2xl font-semibold">Chama and SACCO Management System</h1>
        <p className="mt-2 text-stone-600">Log in to see your groups and savings.</p>

        <form
          className="mt-6 space-y-4"
          onSubmit={(event) => {
            event.preventDefault()
            void logIn()
          }}
        >
          <label className="block text-sm font-medium">
            Phone number
            <input
              className={INPUT_STYLE}
              type="tel"
              autoComplete="username"
              placeholder="0700 000 001"
              maxLength={30}
              required
              value={phone}
              onChange={(event) => setPhone(event.target.value)}
            />
          </label>

          <label className="block text-sm font-medium">
            Password
            <input
              className={INPUT_STYLE}
              type="password"
              autoComplete="current-password"
              maxLength={128}
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          </label>

          {error && (
            <p role="alert" className="text-sm font-medium text-red-700">
              {error}
            </p>
          )}

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full rounded-md bg-emerald-700 px-4 py-2 font-medium text-white hover:bg-emerald-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-700 disabled:opacity-60"
          >
            {isSubmitting ? 'Logging in...' : 'Log in'}
          </button>
        </form>
      </section>
    </main>
  )
}
