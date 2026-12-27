import { useState } from 'react'
import TextField from '../../components/TextField'
import { api, errorMessage, type User } from '../../lib/api'

type LoginPageProps = {
  onLogin: (user: User) => void
  onUseSetupCode: () => void
}

export default function LoginPage({ onLogin, onUseSetupCode }: LoginPageProps) {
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
      setError(errorMessage(caught))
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
          <TextField
            label="Phone number"
            type="tel"
            autoComplete="username"
            placeholder="0700 000 001"
            maxLength={30}
            required
            value={phone}
            onChange={setPhone}
          />
          <TextField
            label="Password"
            type="password"
            autoComplete="current-password"
            maxLength={128}
            required
            value={password}
            onChange={setPassword}
          />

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

        <button
          type="button"
          onClick={onUseSetupCode}
          className="mt-4 text-sm font-medium text-emerald-800 underline underline-offset-2"
        >
          New here? Use your setup code
        </button>
      </section>
    </main>
  )
}
