export type Role = 'admin' | 'treasurer' | 'secretary' | 'member'

export type Group = {
  id: number
  name: string
  /** Your role in the group, or null if you only see it as system admin. */
  role: Role | null
  /** Your own entry in the member list, or null if you are not in the group. */
  membership_id: number | null
}

export const ROLE_NAMES: Record<Role, string> = {
  admin: 'Group admin',
  treasurer: 'Treasurer',
  secretary: 'Secretary',
  member: 'Member',
}
