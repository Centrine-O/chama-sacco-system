import { useState } from 'react'
import TextField from '../../components/TextField'
import { api, errorMessage, type User } from '../../lib/api'

type SetupPageProps = {
  onLogin: (user: User) => void
  onBack: () => void
}

/** Where a new person uses their one-time code to choose a password. */
export default function SetupPage({ onLogin, onBack }: SetupPageProps) {
  const [phone, setPhone] = useState('')
  const [code, setCode] = useState('')
  const [password, setPassword] = useState('')
  const [repeated, setRepeated] = useState('')
  const [error, setError] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)

  async function savePassword() {
    if (password !== repeated) {
      setError('The two passwords are not the same.')
      return
    }
    setError('')
    setIsSubmitting(true)
    try {
      onLogin(await api<User>('/auth/setup', 'POST', { phone, code, new_password: password }))
    } catch (caught) {
      setError(errorMessage(caught))
      setIsSubmitting(false)
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-stone-100 p-6 text-stone-900">
      <section className="w-full max-w-md rounded-lg border border-stone-200 bg-white p-8">
        <h1 className="text-2xl font-semibold">Choose your password</h1>
        <p className="mt-2 text-stone-600">
          Use the setup code your group gave you. You only need to do this once.
        </p>

        <form
          className="mt-6 space-y-4"
          onSubmit={(event) => {
            event.preventDefault()
            void savePassword()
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
            label="Setup code"
            autoComplete="off"
            maxLength={30}
            required
            value={code}
            onChange={setCode}
          />
          <TextField
            label="New password (at least 10 characters)"
            type="password"
            autoComplete="new-password"
            minLength={10}
            maxLength={128}
            required
            value={password}
            onChange={setPassword}
          />
          <TextField
            label="New password again"
            type="password"
            autoComplete="new-password"
            maxLength={128}
            required
            value={repeated}
            onChange={setRepeated}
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
            {isSubmitting ? 'Saving...' : 'Save password and log in'}
          </button>
        </form>

        <button
          type="button"
          onClick={onBack}
          className="mt-4 text-sm font-medium text-emerald-800 underline underline-offset-2"
        >
          Back to login
        </button>
      </section>
    </main>
  )
}
