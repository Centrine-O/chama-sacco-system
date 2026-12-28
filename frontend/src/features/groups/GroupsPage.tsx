import { useCallback, useEffect, useState } from 'react'
import TextField from '../../components/TextField'
import { api, errorMessage } from '../../lib/api'
import { ROLE_NAMES, type Group } from './groups'
import MembersPage from './MembersPage'
import SetupCodeNotice from './SetupCodeNotice'

type CreatedGroup = {
  id: number
  name: string
  admin_name: string
  admin_phone: string
  setup_code: string | null
}

export default function GroupsPage({ isSystemAdmin }: { isSystemAdmin: boolean }) {
  const [groups, setGroups] = useState<Group[] | null>(null)
  const [openGroupId, setOpenGroupId] = useState<number | null>(null)
  const [error, setError] = useState('')

  const loadGroups = useCallback(async () => {
    try {
      setGroups(await api<Group[]>('/groups'))
      setError('')
    } catch (caught) {
      setError(errorMessage(caught))
    }
  }, [])

  useEffect(() => {
    void loadGroups()
  }, [loadGroups])

  // Looked up each time, so losing your place in a group closes its page.
  const openGroup = groups?.find((group) => group.id === openGroupId && group.role)
  if (openGroup) {
    return (
      <MembersPage
        group={openGroup}
        onBack={() => setOpenGroupId(null)}
        onRolesChanged={loadGroups}
      />
    )
  }

  return (
    <div className="mt-10 grid items-start gap-8 md:grid-cols-2">
      <section>
        <h2 className="text-lg font-semibold">{isSystemAdmin ? 'All groups' : 'Your groups'}</h2>
        {error && (
          <p role="alert" className="mt-3 text-sm font-medium text-red-700">
            {error}
          </p>
        )}
        {groups?.length === 0 && (
          <p className="mt-3 text-stone-600">
            {isSystemAdmin
              ? 'No groups yet. Create the first one with the form.'
              : 'You are not in a group yet. Ask your group admin to add you.'}
          </p>
        )}
        {groups && groups.length > 0 && (
          <ul className="mt-3 divide-y divide-stone-200 rounded-lg border border-stone-200 bg-white">
            {groups.map((group) => (
              <li key={group.id} className="flex justify-between gap-4 px-4 py-3">
                {group.role ? (
                  <>
                    <button
                      type="button"
                      onClick={() => setOpenGroupId(group.id)}
                      className="text-left font-medium text-emerald-800 underline underline-offset-2"
                    >
                      {group.name}
                    </button>
                    <span className="text-stone-600">{ROLE_NAMES[group.role]}</span>
                  </>
                ) : (
                  <span className="font-medium">{group.name}</span>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>

      {isSystemAdmin && <CreateGroup onCreated={loadGroups} />}
    </div>
  )
}

function CreateGroup({ onCreated }: { onCreated: () => Promise<void> }) {
  const [name, setName] = useState('')
  const [adminName, setAdminName] = useState('')
  const [adminPhone, setAdminPhone] = useState('')
  const [created, setCreated] = useState<CreatedGroup | null>(null)
  const [error, setError] = useState('')
  const [isSaving, setIsSaving] = useState(false)

  async function createGroup() {
    setError('')
    setCreated(null)
    setIsSaving(true)
    try {
      setCreated(
        await api<CreatedGroup>('/groups', 'POST', {
          name,
          admin_name: adminName,
          admin_phone: adminPhone,
        }),
      )
      setName('')
      setAdminName('')
      setAdminPhone('')
      await onCreated()
    } catch (caught) {
      setError(errorMessage(caught))
    } finally {
      setIsSaving(false)
    }
  }

  return (
    <section className="rounded-lg border border-stone-200 bg-white p-6">
      <h2 className="text-lg font-semibold">Create a group</h2>
      <form
        className="mt-4 space-y-4"
        onSubmit={(event) => {
          event.preventDefault()
          void createGroup()
        }}
      >
        <TextField label="Group name" required maxLength={120} value={name} onChange={setName} />
        <TextField
          label="Group admin's full name"
          required
          maxLength={120}
          autoComplete="off"
          value={adminName}
          onChange={setAdminName}
        />
        <TextField
          label="Group admin's phone number"
          type="tel"
          required
          maxLength={30}
          autoComplete="off"
          placeholder="0700 000 001"
          value={adminPhone}
          onChange={setAdminPhone}
        />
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
          {isSaving ? 'Creating...' : 'Create group'}
        </button>
      </form>

      {created && (
        <SetupCodeNotice
          title={`${created.name} was created.`}
          personName={created.admin_name}
          phone={created.admin_phone}
          setupCode={created.setup_code}
        />
      )}
    </section>
  )
}
