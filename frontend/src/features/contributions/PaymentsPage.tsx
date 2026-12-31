import { useCallback, useEffect, useState } from 'react'
import FormCard from '../../components/FormCard'
import SelectField from '../../components/SelectField'
import TextField from '../../components/TextField'
import { api, errorMessage } from '../../lib/api'
import { formatCents, formatDate, today } from '../../lib/format'
import type { Group } from '../groups/groups'

type Method = 'cash' | 'mpesa' | 'bank'

/** Where one member stands with one contribution. */
type Account = {
  membership_id: number
  full_name: string
  is_active: boolean
  plan_id: number
  plan_name: string
  paid_cents: number
  behind_cents: number
  ahead_cents: number
  dues: { due_on: string; amount_cents: number; paid_cents: number }[]
}

type Payment = {
  id: number
  full_name: string
  plan_name: string
  amount_cents: number
  paid_on: string
  method: Method
  reference: string | null
  recorded_by: string
  cancelled_on: string | null
  cancelled_by: string | null
  cancel_reason: string | null
}

const METHOD_NAMES: Record<Method, string> = { cash: 'Cash', mpesa: 'M-Pesa', bank: 'Bank' }

export default function PaymentsPage({ group, onBack }: { group: Group; onBack: () => void }) {
  const url = `/groups/${group.id}`
  const [accounts, setAccounts] = useState<Account[] | null>(null)
  const [payments, setPayments] = useState<Payment[]>([])
  const [error, setError] = useState('')
  const isTreasurer = group.role === 'treasurer'
  const canCancel = isTreasurer || group.role === 'admin'

  const load = useCallback(async () => {
    try {
      const [newAccounts, newPayments] = await Promise.all([
        api<Account[]>(`${url}/accounts`),
        api<Payment[]>(`${url}/payments`),
      ])
      setAccounts(newAccounts)
      setPayments(newPayments)
      setError('')
    } catch (caught) {
      setError(errorMessage(caught))
    }
  }, [url])

  useEffect(() => {
    void load()
  }, [load])

  async function cancelPayment(payment: Payment) {
    const reason = window.prompt(
      `Cancel ${formatCents(payment.amount_cents)} from ${payment.full_name}? The record is kept. Give a reason:`,
    )
    if (reason === null) return
    try {
      await api(`${url}/payments/${payment.id}/cancel`, 'POST', { reason })
      await load()
    } catch (caught) {
      setError(errorMessage(caught))
    }
  }

  return (
    <div className="mt-10">
      <button
        type="button"
        onClick={onBack}
        className="text-sm font-medium text-emerald-800 underline underline-offset-2"
      >
        Back to members
      </button>
      <h2 className="mt-3 text-xl font-semibold">Payments for {group.name}</h2>
      {group.role === 'member' && (
        <p className="mt-1 text-stone-600">Only you and the group's officers can see your figures.</p>
      )}
      {error && (
        <p role="alert" className="mt-3 text-sm font-medium text-red-700">
          {error}
        </p>
      )}

      {accounts?.length === 0 && (
        <p className="mt-6 text-stone-600">
          Nothing to show yet. The group admin needs to set up a contribution first.
        </p>
      )}
      {accounts && accounts.length > 0 && (
        <div className="mt-6 grid items-start gap-8 lg:grid-cols-[2fr_1fr]">
          <div className="space-y-8">
            <AccountList accounts={accounts} />
            <PaymentList payments={payments} onCancel={canCancel ? cancelPayment : null} />
          </div>
          {isTreasurer && (
            <RecordPayment url={`${url}/payments`} accounts={accounts} onSaved={load} />
          )}
        </div>
      )}
    </div>
  )
}

function AccountList({ accounts }: { accounts: Account[] }) {
  return (
    <section>
      <h3 className="text-lg font-semibold">Who has paid</h3>
      <ul className="mt-3 divide-y divide-stone-200 rounded-lg border border-stone-200 bg-white">
        {accounts.map((account) => (
          <li key={`${account.membership_id}-${account.plan_id}`} className="px-4 py-3">
            <div className="flex justify-between gap-4">
              <div>
                <p className="font-medium">
                  {account.full_name}
                  {!account.is_active && ' (left the group)'}
                </p>
                <p className="text-sm text-stone-600">
                  {account.plan_name}, {formatCents(account.paid_cents)} paid in total
                </p>
              </div>
              <Standing account={account} />
            </div>
            {account.dues.length > 0 && (
              <details className="mt-2 text-sm">
                <summary className="cursor-pointer font-medium text-emerald-800">Due dates</summary>
                <ul className="mt-1 space-y-1 text-stone-600">
                  {account.dues.map((due) => (
                    <li key={due.due_on}>
                      {formatDate(due.due_on)}: {formatCents(due.paid_cents)} of{' '}
                      {formatCents(due.amount_cents)} paid
                    </li>
                  ))}
                </ul>
              </details>
            )}
          </li>
        ))}
      </ul>
    </section>
  )
}

function Standing({ account }: { account: Account }) {
  if (account.behind_cents > 0) {
    return (
      <p className="text-right font-medium text-red-700">
        {formatCents(account.behind_cents)} behind
      </p>
    )
  }
  if (account.ahead_cents > 0) {
    return (
      <p className="text-right font-medium text-emerald-800">
        {formatCents(account.ahead_cents)} ahead
      </p>
    )
  }
  return (
    <p className="text-right text-stone-600">
      {account.dues.length === 0 ? 'Nothing due yet' : 'Up to date'}
    </p>
  )
}

type PaymentListProps = {
  payments: Payment[]
  /** Null for people who may not cancel payments. */
  onCancel: ((payment: Payment) => Promise<void>) | null
}

function PaymentList({ payments, onCancel }: PaymentListProps) {
  return (
    <section>
      <h3 className="text-lg font-semibold">Payments received</h3>
      {payments.length === 0 ? (
        <p className="mt-3 text-stone-600">No payments recorded yet.</p>
      ) : (
        <ul className="mt-3 divide-y divide-stone-200 rounded-lg border border-stone-200 bg-white">
          {payments.map((payment) => (
            <li key={payment.id} className="px-4 py-3">
              <div className="flex justify-between gap-4 font-medium">
                <span>{payment.full_name}</span>
                <span
                  className={`whitespace-nowrap ${payment.cancelled_on ? 'text-stone-600 line-through' : ''}`}
                >
                  {formatCents(payment.amount_cents)}
                </span>
              </div>
              <p className="mt-1 text-sm text-stone-600">
                {payment.plan_name}, {formatDate(payment.paid_on)}, {METHOD_NAMES[payment.method]}
                {payment.reference && ` ${payment.reference}`}. Recorded by {payment.recorded_by}.
              </p>
              {payment.cancelled_on ? (
                <p className="mt-1 text-sm font-medium text-red-700">
                  Cancelled by {payment.cancelled_by} on {formatDate(payment.cancelled_on)}:{' '}
                  {payment.cancel_reason}
                </p>
              ) : (
                onCancel && (
                  <button
                    type="button"
                    onClick={() => void onCancel(payment)}
                    aria-label={`Cancel ${formatCents(payment.amount_cents)} from ${payment.full_name}`}
                    className="mt-1 text-sm font-medium text-red-700 underline underline-offset-2"
                  >
                    Cancel this payment
                  </button>
                )
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

type RecordPaymentProps = { url: string; accounts: Account[]; onSaved: () => Promise<void> }

function RecordPayment({ url, accounts, onSaved }: RecordPaymentProps) {
  // Both start empty, so money is never recorded for the first name by accident.
  const [membershipId, setMembershipId] = useState('')
  const [planId, setPlanId] = useState('')
  const [amount, setAmount] = useState('')
  const [paidOn, setPaidOn] = useState(today)
  const [method, setMethod] = useState<Method>('mpesa')
  const [reference, setReference] = useState('')

  const members = new Map(accounts.map((account) => [account.membership_id, account]))
  const plans = accounts.filter((account) => String(account.membership_id) === membershipId)

  async function save() {
    await api(url, 'POST', {
      membership_id: Number(membershipId),
      plan_id: Number(planId),
      amount,
      paid_on: paidOn,
      method,
      reference: reference || null,
    })
    setMembershipId('')
    setPlanId('')
    setAmount('')
    setReference('')
    await onSaved()
  }

  return (
    <FormCard title="Record a payment" button="Record payment" save={save}>
      <SelectField
        label="Member"
        required
        value={membershipId}
        onChange={(value) => {
          setMembershipId(value)
          setPlanId('')
        }}
      >
        <option value="">Choose a member</option>
        {[...members.values()].map((member) => (
          <option key={member.membership_id} value={member.membership_id}>
            {member.full_name}
            {!member.is_active && ' (left the group)'}
          </option>
        ))}
      </SelectField>
      <SelectField label="Contribution" required value={planId} onChange={setPlanId}>
        <option value="">{membershipId ? 'Choose a contribution' : 'Choose a member first'}</option>
        {plans.map((plan) => (
          <option key={plan.plan_id} value={plan.plan_id}>
            {plan.plan_name}
          </option>
        ))}
      </SelectField>
      <TextField
        label="Amount (KES)"
        inputMode="decimal"
        required
        autoComplete="off"
        placeholder="1,000"
        value={amount}
        onChange={setAmount}
      />
      <TextField
        label="Date paid"
        type="date"
        required
        max={today()}
        value={paidOn}
        onChange={setPaidOn}
      />
      <SelectField
        label="How they paid"
        value={method}
        onChange={(value) => setMethod(value as Method)}
      >
        {Object.entries(METHOD_NAMES).map(([value, label]) => (
          <option key={value} value={value}>
            {label}
          </option>
        ))}
      </SelectField>
      <TextField
        label="Reference, such as an M-Pesa code (optional)"
        maxLength={50}
        autoComplete="off"
        value={reference}
        onChange={setReference}
      />
    </FormCard>
  )
}
