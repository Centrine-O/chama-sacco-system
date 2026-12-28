import { useCallback, useEffect, useState } from 'react'
import TextField from '../../components/TextField'
import { api, errorMessage } from '../../lib/api'
import { ROLE_NAMES, type Group, type Role } from './groups'
import SetupCodeNotice from './SetupCodeNotice'

type Member = {
  id: number
  full_name: string
  role: Role
  /** These two are null unless you are an officer. */
  phone: string | null
  needs_setup: boolean | null
}

type AddedMember = Member & { phone: string; setup_code: string | null }

type MembersPageProps = {
  group: Group
  onBack: () => void
}

export default function MembersPage({ group, onBack }: MembersPageProps) {
  const [members, setMembers] = useState<Member[] | null>(null)
  // The latest setup code to pass on. Only one shows at a time, so a code that
  // has been replaced never stays on the page.
  const [notice, setNotice] = useState<{ title: string; member: AddedMember } | null>(null)
  const [error, setError] = useState('')
  const canSeeDetails = group.role !== 'member'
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

  async function replaceCode(member: Member) {
    setError('')
    try {
      const updated = await api<AddedMember>(
        `/groups/${group.id}/members/${member.id}/setup-code`,
        'POST',
      )
      setNotice({
        title: `New code for ${updated.full_name}. The old one no longer works.`,
        member: updated,
      })
    } catch (caught) {
      setError(errorMessage(caught))
    }
  }

  function canReplaceCode(member: Member) {
    return member.needs_setup && canAdd && (group.role === 'admin' || member.role === 'member')
  }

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

      {notice && (
        <SetupCodeNotice
          title={notice.title}
          personName={notice.member.full_name}
          phone={notice.member.phone}
          setupCode={notice.member.setup_code}
        />
      )}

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
                    {canSeeDetails && <th className="px-4 py-2 font-medium">Phone</th>}
                  </tr>
                </thead>
                <tbody className="divide-y divide-stone-200">
                  {members.map((member) => (
                    <tr key={member.id}>
                      <td className="px-4 py-3">
                        <p className="font-medium">{member.full_name}</p>
                        {member.needs_setup && (
                          <p className="text-sm text-stone-600">
                            Has not chosen a password yet
                            {canReplaceCode(member) && (
                              <button
                                type="button"
                                onClick={() => void replaceCode(member)}
                                aria-label={`New code for ${member.full_name}`}
                                className="ml-2 font-medium text-emerald-800 underline underline-offset-2"
                              >
                                New code
                              </button>
                            )}
                          </p>
                        )}
                      </td>
                      <td className="px-4 py-3">{ROLE_NAMES[member.role]}</td>
                      {canSeeDetails && (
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
            onAdded={async (member) => {
              setNotice({ title: `${member.full_name} was added.`, member })
              await loadMembers()
            }}
          />
        )}
      </div>
    </div>
  )
}

type AddMemberProps = {
  groupId: number
  canChooseRole: boolean
  onAdded: (member: AddedMember) => Promise<void>
}

function AddMember({ groupId, canChooseRole, onAdded }: AddMemberProps) {
  const [fullName, setFullName] = useState('')
  const [phone, setPhone] = useState('')
  const [role, setRole] = useState<Role>('member')
  const [error, setError] = useState('')
  const [isSaving, setIsSaving] = useState(false)

  async function addMember() {
    setError('')
    setIsSaving(true)
    try {
      const added = await api<AddedMember>(`/groups/${groupId}/members`, 'POST', {
        full_name: fullName,
        phone,
        role,
      })
      setFullName('')
      setPhone('')
      setRole('member')
      await onAdded(added)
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
    </section>
  )
}
