import { useState, type ReactNode } from 'react'
import { errorMessage } from '../lib/api'

type FormCardProps = {
  title: string
  button: string
  save: () => Promise<void>
  children: ReactNode
}

/** A titled form that shows its own errors. `save` throws if it fails. */
export default function FormCard({ title, button, save, children }: FormCardProps) {
  const [error, setError] = useState('')
  const [isSaving, setIsSaving] = useState(false)

  async function submit() {
    setError('')
    setIsSaving(true)
    try {
      await save()
    } catch (caught) {
      setError(errorMessage(caught))
    } finally {
      setIsSaving(false)
    }
  }

  return (
    <section className="rounded-lg border border-stone-200 bg-white p-6">
      <h3 className="text-lg font-semibold">{title}</h3>
      <form
        className="mt-4 space-y-4"
        onSubmit={(event) => {
          event.preventDefault()
          void submit()
        }}
      >
        {children}
        {error && (
          <p role="alert" className="text-sm font-medium text-red-700">
            {error}
          </p>
        )}
        <button
          type="submit"
          disabled={isSaving}
          className="rounded-md bg-emerald-700 px-4 py-2 font-medium text-white hover:bg-emerald-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-700 disabled:opacity-60"
        >
          {isSaving ? 'Saving...' : button}
        </button>
      </form>
    </section>
  )
}
