import { useCallback, useEffect, useState } from 'react'
import TextField from '../../components/TextField'
import { api, errorMessage } from '../../lib/api'
import ContributionsPage from '../contributions/ContributionsPage'
import PaymentsPage from '../contributions/PaymentsPage'
import { ROLE_NAMES, type Group, type Role } from './groups'
import NextOfKinPage from './NextOfKinPage'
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
  /** Called after a change that could affect your own role in the group. */
  onRolesChanged: () => Promise<void>
}

export default function MembersPage({ group, onBack, onRolesChanged }: MembersPageProps) {
  const [members, setMembers] = useState<Member[] | null>(null)
  // The latest setup code to pass on. Only one shows at a time, so a code that
  // has been replaced never stays on the page.
  const [notice, setNotice] = useState<{ title: string; member: AddedMember } | null>(null)
  const [kinMember, setKinMember] = useState<Member | null>(null)
  const [openPage, setOpenPage] = useState<'contributions' | 'payments' | null>(null)
  const [error, setError] = useState('')
  const canSeeDetails = group.role !== 'member'
  const isAdmin = group.role === 'admin'
  const canAdd = isAdmin || group.role === 'secretary'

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

  async function changeRole(member: Member, role: Role) {
    if (!window.confirm(`Change ${member.full_name}'s role to ${ROLE_NAMES[role]}?`)) return
    await saveChange(() => api(`/groups/${group.id}/members/${member.id}`, 'PATCH', { role }))
  }

  async function removeMember(member: Member) {
    const question = `Remove ${member.full_name} from ${group.name}? They lose access now, but their history is kept.`
    if (!window.confirm(question)) return
    await saveChange(() => api(`/groups/${group.id}/members/${member.id}`, 'DELETE'))
  }

  async function saveChange(change: () => Promise<unknown>) {
    setError('')
    try {
      await change()
      await Promise.all([loadMembers(), onRolesChanged()])
    } catch (caught) {
      setError(errorMessage(caught))
    }
  }

  function canReplaceCode(member: Member) {
    return member.needs_setup && canAdd && (isAdmin || member.role === 'member')
  }

  if (openPage === 'contributions') {
    return <ContributionsPage group={group} onBack={() => setOpenPage(null)} />
  }
  if (openPage === 'payments') {
    return <PaymentsPage group={group} onBack={() => setOpenPage(null)} />
  }

  if (kinMember) {
    return (
      <NextOfKinPage
        groupId={group.id}
        membershipId={kinMember.id}
        memberName={kinMember.full_name}
        onBack={() => setKinMember(null)}
      />
    )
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
      <div className="mt-2 flex gap-6">
        <button
          type="button"
          onClick={() => setOpenPage('contributions')}
          className="font-medium text-emerald-800 underline underline-offset-2"
        >
          Contributions
        </button>
        <button
          type="button"
          onClick={() => setOpenPage('payments')}
          className="font-medium text-emerald-800 underline underline-offset-2"
        >
          Payments
        </button>
      </div>

      {notice && (
        <SetupCodeNotice
          title={notice.title}
          personName={notice.member.full_name}
          phone={notice.member.phone}
          setupCode={notice.member.setup_code}
        />
      )}

      <div className="mt-6 grid items-start gap-8 lg:grid-cols-[2fr_1fr]">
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
                    {isAdmin && (
                      <th className="px-4 py-2">
                        <span className="sr-only">Remove</span>
                      </th>
                    )}
                  </tr>
                </thead>
                <tbody className="divide-y divide-stone-200">
                  {members.map((member) => (
                    <tr key={member.id}>
                      <td className="px-4 py-3">
                        <p className="font-medium">
                          {member.full_name}
                          {member.id === group.membership_id && ' (you)'}
                        </p>
                        {(canAdd || member.id === group.membership_id) && (
                          <button
                            type="button"
                            onClick={() => setKinMember(member)}
                            aria-label={`Next of kin for ${member.full_name}`}
                            className="text-sm font-medium text-emerald-800 underline underline-offset-2"
                          >
                            Next of kin
                          </button>
                        )}
                        {member.needs_setup && (
                          <p className="text-sm text-stone-600">
                            Has not chosen a password yet
                            {canReplaceCode(member) && (
                              <button
                                type="button"
                                onClick={() => void replaceCode(member)}
                                aria-label={`New code for ${member.full_name}`}
                                className="block font-medium text-emerald-800 underline underline-offset-2"
                              >
                                New code
                              </button>
                            )}
                          </p>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        {isAdmin ? (
                          <RoleSelect
                            aria-label={`Role of ${member.full_name}`}
                            value={member.role}
                            onChange={(role) => void changeRole(member, role)}
                          />
                        ) : (
                          ROLE_NAMES[member.role]
                        )}
                      </td>
                      {canSeeDetails && (
                        <td className="px-4 py-3 whitespace-nowrap">{member.phone}</td>
                      )}
                      {isAdmin && (
                        <td className="px-4 py-3">
                          <button
                            type="button"
                            onClick={() => void removeMember(member)}
                            aria-label={`Remove ${member.full_name}`}
                            className="text-sm font-medium text-red-700 underline underline-offset-2"
                          >
                            Remove
                          </button>
                        </td>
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
            canChooseRole={isAdmin}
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

type RoleSelectProps = {
  value: Role
  onChange: (role: Role) => void
  'aria-label'?: string
}

function RoleSelect({ value, onChange, 'aria-label': ariaLabel }: RoleSelectProps) {
  return (
    <select
      aria-label={ariaLabel}
      className="mt-1 w-full min-w-40 rounded-md border border-stone-400 bg-white px-3 py-2 focus:border-emerald-700 focus:outline-2 focus:outline-emerald-700"
      value={value}
      onChange={(event) => onChange(event.target.value as Role)}
    >
      <option value="member">{ROLE_NAMES.member}</option>
      <option value="secretary">{ROLE_NAMES.secretary}</option>
      <option value="treasurer">{ROLE_NAMES.treasurer}</option>
      <option value="admin">{ROLE_NAMES.admin}</option>
    </select>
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
            <RoleSelect value={role} onChange={setRole} />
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
