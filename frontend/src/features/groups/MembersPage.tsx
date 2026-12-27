import { useCallback, useEffect, useState } from 'react'
import TextField from '../../components/TextField'
import { api, errorMessage } from '../../lib/api'
import { ROLE_NAMES, type Group, type Role } from './groups'
import SetupCodeNotice from './SetupCodeNotice'

type Member = {
  id: number
  full_name: string
  role: Role
  /** Null unless you are an officer. */
  phone: string | null
}

type AddedMember = Member & { phone: string; setup_code: string | null }

type MembersPageProps = {
  group: Group
  onBack: () => void
}

export default function MembersPage({ group, onBack }: MembersPageProps) {
  const [members, setMembers] = useState<Member[] | null>(null)
  const [error, setError] = useState('')
  const canSeePhones = group.role !== 'member'
  const canAdd = group.role === 'admin' || group.role === 'secretary'

  const loadMembers = useCallback(async () => {
    try {
      setMembers(await api<Member[]>(`/groups/${group.id}/members`))
      setError('')
    } catch (caught) {
      setError(errorMessage(caught))
    }
  }, [group.id])

  useEffect(() => {
    void loadMembers()
  }, [loadMembers])

  return (
    <div className="mt-10">
      <button
        type="button"
        onClick={onBack}
        className="text-sm font-medium text-emerald-800 underline underline-offset-2"
      >
        Back to groups
      </button>
      <h2 className="mt-3 text-xl font-semibold">{group.name}</h2>

      <div className="mt-6 grid items-start gap-8 md:grid-cols-2">
        <section>
          <h3 className="text-lg font-semibold">Members{members && ` (${members.length})`}</h3>
          {error && (
            <p role="alert" className="mt-3 text-sm font-medium text-red-700">
              {error}
            </p>
          )}
          {members && (
            <div className="mt-3 overflow-x-auto rounded-lg border border-stone-200 bg-white">
              <table className="w-full text-left">
                <thead className="border-b border-stone-200 text-sm text-stone-600">
                  <tr>
                    <th className="px-4 py-2 font-medium">Name</th>
                    <th className="px-4 py-2 font-medium">Role</th>
                    {canSeePhones && <th className="px-4 py-2 font-medium">Phone</th>}
                  </tr>
                </thead>
                <tbody className="divide-y divide-stone-200">
                  {members.map((member) => (
                    <tr key={member.id}>
                      <td className="px-4 py-3 font-medium">{member.full_name}</td>
                      <td className="px-4 py-3">{ROLE_NAMES[member.role]}</td>
                      {canSeePhones && (
                        <td className="px-4 py-3 whitespace-nowrap">{member.phone}</td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        {canAdd && (
          <AddMember
            groupId={group.id}
            canChooseRole={group.role === 'admin'}
            onAdded={loadMembers}
          />
        )}
      </div>
    </div>
  )
}

type AddMemberProps = {
  groupId: number
  canChooseRole: boolean
  onAdded: () => Promise<void>
}

function AddMember({ groupId, canChooseRole, onAdded }: AddMemberProps) {
  const [fullName, setFullName] = useState('')
  const [phone, setPhone] = useState('')
  const [role, setRole] = useState<Role>('member')
  const [added, setAdded] = useState<AddedMember | null>(null)
  const [error, setError] = useState('')
  const [isSaving, setIsSaving] = useState(false)

  async function addMember() {
    setError('')
    setAdded(null)
    setIsSaving(true)
    try {
      setAdded(
        await api<AddedMember>(`/groups/${groupId}/members`, 'POST', {
          full_name: fullName,
          phone,
          role,
        }),
      )
      setFullName('')
      setPhone('')
      setRole('member')
      await onAdded()
    } catch (caught) {
      setError(errorMessage(caught))
    } finally {
      setIsSaving(false)
    }
  }

  return (
    <section className="rounded-lg border border-stone-200 bg-white p-6">
      <h3 className="text-lg font-semibold">Add a member</h3>
      <form
        className="mt-4 space-y-4"
        onSubmit={(event) => {
          event.preventDefault()
          void addMember()
        }}
      >
        <TextField
          label="Full name"
          required
          maxLength={120}
          autoComplete="off"
          value={fullName}
          onChange={setFullName}
        />
        <TextField
          label="Phone number"
          type="tel"
          required
          maxLength={30}
          autoComplete="off"
          placeholder="0700 000 001"
          value={phone}
          onChange={setPhone}
        />
        {canChooseRole && (
          <label className="block text-sm font-medium">
            Role
            <select
              className="mt-1 w-full rounded-md border border-stone-400 bg-white px-3 py-2 focus:border-emerald-700 focus:outline-2 focus:outline-emerald-700"
              value={role}
              onChange={(event) => setRole(event.target.value as Role)}
            >
              <option value="member">{ROLE_NAMES.member}</option>
              <option value="secretary">{ROLE_NAMES.secretary}</option>
              <option value="treasurer">{ROLE_NAMES.treasurer}</option>
              <option value="admin">{ROLE_NAMES.admin}</option>
            </select>
          </label>
        )}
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
          {isSaving ? 'Adding...' : 'Add member'}
        </button>
      </form>

      {added && (
        <SetupCodeNotice
          title={`${added.full_name} was added.`}
          personName={added.full_name}
          phone={added.phone}
          setupCode={added.setup_code}
        />
      )}
    </section>
  )
}
