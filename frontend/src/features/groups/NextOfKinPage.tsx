import { useEffect, useState } from 'react'
import TextField from '../../components/TextField'
import { api, errorMessage } from '../../lib/api'

const MAX_PEOPLE = 5

type SavedKin = {
  people: { full_name: string; relationship: string; phone: string | null }[]
  updated_by: string | null
  updated_at: string | null
}

type Person = { key: number; fullName: string; relationship: string; phone: string }

type NextOfKinPageProps = {
  groupId: number
  membershipId: number
  memberName: string
  onBack: () => void
}

let nextKey = 0
function newPerson(): Person {
  nextKey += 1
  return { key: nextKey, fullName: '', relationship: '', phone: '' }
}

export default function NextOfKinPage(props: NextOfKinPageProps) {
  const { groupId, membershipId, memberName, onBack } = props
  const url = `/groups/${groupId}/members/${membershipId}/next-of-kin`
  const [people, setPeople] = useState<Person[] | null>(null)
  const [lastChange, setLastChange] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [isSaving, setIsSaving] = useState(false)

  function show(saved: SavedKin) {
    setPeople(
      saved.people.length === 0
        ? [newPerson()]
        : saved.people.map((person) => ({
            ...newPerson(),
            fullName: person.full_name,
            relationship: person.relationship,
            phone: person.phone ?? '',
          })),
    )
    setLastChange(
      saved.updated_at
        ? `Last changed by ${saved.updated_by} on ${new Date(saved.updated_at).toLocaleString('en-KE', { dateStyle: 'long', timeStyle: 'short' })}`
        : 'Nothing recorded yet',
    )
  }

  useEffect(() => {
    let isCurrent = true
    api<SavedKin>(url)
      .then((saved) => {
        if (isCurrent) show(saved)
      })
      .catch((caught: unknown) => {
        if (isCurrent) setError(errorMessage(caught))
      })
    return () => {
      isCurrent = false
    }
  }, [url])

  function edit(key: number, change: Partial<Person>) {
    setMessage('')
    setPeople(
      (current) =>
        current?.map((person) => (person.key === key ? { ...person, ...change } : person)) ?? null,
    )
  }

  async function save(list: Person[]) {
    setError('')
    setMessage('')
    setIsSaving(true)
    try {
      show(
        await api<SavedKin>(url, 'PUT', {
          people: list.map((person) => ({
            full_name: person.fullName,
            relationship: person.relationship,
            phone: person.phone || null,
          })),
        }),
      )
      setMessage('Next of kin saved.')
    } catch (caught) {
      setError(errorMessage(caught))
    } finally {
      setIsSaving(false)
    }
  }

  return (
    <div className="mt-10 max-w-xl">
      <button
        type="button"
        onClick={onBack}
        className="text-sm font-medium text-emerald-800 underline underline-offset-2"
      >
        Back to members
      </button>
      <h2 className="mt-3 text-xl font-semibold">Next of kin for {memberName}</h2>
      <p className="mt-1 text-stone-600">
        The people to contact if something happens. Only the member, the group admin and the
        secretary can see this.
      </p>

      {people && (
        <form
          className="mt-6 space-y-6 rounded-lg border border-stone-200 bg-white p-6"
          onSubmit={(event) => {
            event.preventDefault()
            void save(people)
          }}
        >
          <p className="text-sm text-stone-600">{lastChange}</p>
          {people.map((person, index) => (
            <fieldset key={person.key} className="space-y-4 border-t border-stone-200 pt-4">
              <legend className="sr-only">Person {index + 1}</legend>
              <TextField
                label="Full name"
                required
                maxLength={120}
                autoComplete="off"
                value={person.fullName}
                onChange={(fullName) => edit(person.key, { fullName })}
              />
              <TextField
                label="Relationship to the member"
                required
                maxLength={50}
                autoComplete="off"
                placeholder="Spouse, child, parent"
                value={person.relationship}
                onChange={(relationship) => edit(person.key, { relationship })}
              />
              <TextField
                label="Phone number (optional)"
                type="tel"
                maxLength={30}
                autoComplete="off"
                placeholder="0700 000 001"
                value={person.phone}
                onChange={(phone) => edit(person.key, { phone })}
              />
              {people.length > 1 && (
                <button
                  type="button"
                  onClick={() => {
                    setMessage('')
                    setPeople(people.filter((other) => other.key !== person.key))
                  }}
                  className="text-sm font-medium text-red-700 underline underline-offset-2"
                >
                  Remove this person
                </button>
              )}
            </fieldset>
          ))}

          {people.length < MAX_PEOPLE && (
            <button
              type="button"
              onClick={() => {
                setMessage('')
                setPeople([...people, newPerson()])
              }}
              className="text-sm font-medium text-emerald-800 underline underline-offset-2"
            >
              Add another person
            </button>
          )}

          <button
            type="submit"
            disabled={isSaving}
            className="block rounded-md bg-emerald-700 px-4 py-2 font-medium text-white hover:bg-emerald-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-700 disabled:opacity-60"
          >
            {isSaving ? 'Saving...' : 'Save next of kin'}
          </button>
        </form>
      )}

      {message && (
        <p role="status" className="mt-4 font-medium text-emerald-800">
          {message}
        </p>
      )}
      {error && (
        <p role="alert" className="mt-4 text-sm font-medium text-red-700">
          {error}
        </p>
      )}
    </div>
  )
}
