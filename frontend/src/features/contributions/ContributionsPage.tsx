import { useCallback, useEffect, useState, type ReactNode } from 'react'
import TextField from '../../components/TextField'
import { api, errorMessage } from '../../lib/api'
import type { Group } from '../groups/groups'

type Purpose = 'savings' | 'shares' | 'welfare'
type Frequency = 'weekly' | 'monthly'

type Plan = {
  id: number
  name: string
  purpose: Purpose
  amount_cents: number
  frequency: Frequency
  /** Weekly: 1 is Monday and 7 is Sunday. Monthly: day 1 to 28. */
  due_day: number
  starts_on: string
  fine_cents: number
  grace_days: number
}

type Contributions = { share_price_cents: number | null; plans: Plan[] }

const PURPOSE_NAMES: Record<Purpose, string> = {
  savings: 'Savings',
  shares: 'Buys shares',
  welfare: 'Welfare',
}

const WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
const MONTH_DAYS = Array.from({ length: 28 }, (_, index) => String(index + 1))

/** 125050 becomes "KES 1,250.50". */
function formatCents(cents: number): string {
  const shillings = Math.floor(cents / 100).toLocaleString('en-KE')
  return `KES ${shillings}.${String(cents % 100).padStart(2, '0')}`
}

function describeDueDay(plan: Plan): string {
  return plan.frequency === 'weekly'
    ? `Every ${WEEKDAYS[plan.due_day - 1]}`
    : `Day ${plan.due_day} of every month`
}

function describeFine(plan: Plan): string {
  if (plan.fine_cents === 0) return 'No fine'
  if (plan.grace_days === 0) return `${formatCents(plan.fine_cents)} if late`
  const days = plan.grace_days === 1 ? '1 day' : `${plan.grace_days} days`
  return `${formatCents(plan.fine_cents)} if more than ${days} late`
}

function formatDate(isoDate: string): string {
  return new Date(`${isoDate}T00:00:00`).toLocaleDateString('en-KE', { dateStyle: 'medium' })
}

/** Today in the person's own time zone, as a date box needs it. */
function today(): string {
  const now = new Date()
  const month = String(now.getMonth() + 1).padStart(2, '0')
  return `${now.getFullYear()}-${month}-${String(now.getDate()).padStart(2, '0')}`
}

export default function ContributionsPage({ group, onBack }: { group: Group; onBack: () => void }) {
  const url = `/groups/${group.id}`
  const [contributions, setContributions] = useState<Contributions | null>(null)
  const [error, setError] = useState('')
  const isAdmin = group.role === 'admin'

  const load = useCallback(async () => {
    try {
      setContributions(await api<Contributions>(`${url}/contributions`))
      setError('')
    } catch (caught) {
      setError(errorMessage(caught))
    }
  }, [url])

  useEffect(() => {
    void load()
  }, [load])

  return (
    <div className="mt-10">
      <button
        type="button"
        onClick={onBack}
        className="text-sm font-medium text-emerald-800 underline underline-offset-2"
      >
        Back to members
      </button>
      <h2 className="mt-3 text-xl font-semibold">Contributions for {group.name}</h2>
      {error && (
        <p role="alert" className="mt-3 text-sm font-medium text-red-700">
          {error}
        </p>
      )}

      {contributions && (
        <div className="mt-6 grid items-start gap-8 lg:grid-cols-[2fr_1fr]">
          <section>
            <p>
              Share price:{' '}
              <span className="font-medium">
                {contributions.share_price_cents === null
                  ? 'not set'
                  : formatCents(contributions.share_price_cents)}
              </span>
            </p>
            {contributions.plans.length === 0 ? (
              <p className="mt-4 text-stone-600">
                {isAdmin
                  ? 'No contributions yet. Add the first one with the form.'
                  : 'The group admin has not set up any contributions yet.'}
              </p>
            ) : (
              <ul className="mt-4 divide-y divide-stone-200 rounded-lg border border-stone-200 bg-white">
                {contributions.plans.map((plan) => (
                  <li key={plan.id} className="px-4 py-3">
                    <div className="flex justify-between gap-4 font-medium">
                      <span>{plan.name}</span>
                      <span className="whitespace-nowrap">{formatCents(plan.amount_cents)}</span>
                    </div>
                    <p className="mt-1 text-sm text-stone-600">
                      {PURPOSE_NAMES[plan.purpose]}. {describeDueDay(plan)}, from{' '}
                      {formatDate(plan.starts_on)}. {describeFine(plan)}.
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </section>

          {isAdmin && (
            <div className="space-y-6">
              <AddContribution url={`${url}/contributions`} onSaved={load} />
              <SetSharePrice url={`${url}/share-price`} onSaved={load} />
            </div>
          )}
        </div>
      )}
    </div>
  )
}

type FormProps = { url: string; onSaved: () => Promise<void> }

function AddContribution({ url, onSaved }: FormProps) {
  const [name, setName] = useState('')
  const [purpose, setPurpose] = useState<Purpose>('savings')
  const [amount, setAmount] = useState('')
  const [frequency, setFrequency] = useState<Frequency>('monthly')
  const [dueDay, setDueDay] = useState('5')
  const [startsOn, setStartsOn] = useState(today)
  const [fine, setFine] = useState('0')
  const [graceDays, setGraceDays] = useState('0')

  async function save() {
    await api(url, 'POST', {
      name,
      purpose,
      amount,
      frequency,
      due_day: Number(dueDay),
      starts_on: startsOn,
      fine,
      grace_days: Number(graceDays),
    })
    setName('')
    setAmount('')
    await onSaved()
  }

  return (
    <SettingsForm title="Add a contribution" button="Add contribution" save={save}>
      <TextField
        label="Name"
        required
        maxLength={80}
        autoComplete="off"
        placeholder="Monthly savings"
        value={name}
        onChange={setName}
      />
      <Choice label="Purpose" value={purpose} onChange={(value) => setPurpose(value as Purpose)}>
        {Object.entries(PURPOSE_NAMES).map(([value, label]) => (
          <option key={value} value={value}>
            {label}
          </option>
        ))}
      </Choice>
      <TextField
        label="Amount each member pays (KES)"
        inputMode="decimal"
        required
        autoComplete="off"
        placeholder="1,000"
        value={amount}
        onChange={setAmount}
      />
      <Choice
        label="How often"
        value={frequency}
        onChange={(value) => {
          setFrequency(value as Frequency)
          setDueDay(value === 'weekly' ? '1' : '5')
        }}
      >
        <option value="monthly">Every month</option>
        <option value="weekly">Every week</option>
      </Choice>
      <Choice
        label={frequency === 'weekly' ? 'Due day' : 'Due day of the month'}
        value={dueDay}
        onChange={setDueDay}
      >
        {frequency === 'weekly'
          ? WEEKDAYS.map((day, index) => (
              <option key={day} value={index + 1}>
                {day}
              </option>
            ))
          : MONTH_DAYS.map((day) => <option key={day}>{day}</option>)}
      </Choice>
      <TextField
        label="Starts on"
        type="date"
        required
        value={startsOn}
        onChange={setStartsOn}
      />
      <TextField
        label="Fine for paying late (KES, 0 for none)"
        inputMode="decimal"
        required
        autoComplete="off"
        value={fine}
        onChange={setFine}
      />
      <TextField
        label="Extra days before the fine"
        type="number"
        required
        min={0}
        max={28}
        step={1}
        value={graceDays}
        onChange={setGraceDays}
      />
    </SettingsForm>
  )
}

function SetSharePrice({ url, onSaved }: FormProps) {
  const [price, setPrice] = useState('')

  async function save() {
    await api(url, 'PUT', { price })
    setPrice('')
    await onSaved()
  }

  return (
    <SettingsForm title="Share price" button="Save share price" save={save}>
      <TextField
        label="Price of one share (KES)"
        inputMode="decimal"
        required
        autoComplete="off"
        placeholder="100"
        value={price}
        onChange={setPrice}
      />
    </SettingsForm>
  )
}

type SettingsFormProps = {
  title: string
  button: string
  save: () => Promise<void>
  children: ReactNode
}

function SettingsForm({ title, button, save, children }: SettingsFormProps) {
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

type ChoiceProps = {
  label: string
  value: string
  onChange: (value: string) => void
  children: ReactNode
}

function Choice({ label, value, onChange, children }: ChoiceProps) {
  return (
    <label className="block text-sm font-medium">
      {label}
      <select
        className="mt-1 w-full rounded-md border border-stone-400 bg-white px-3 py-2 focus:border-emerald-700 focus:outline-2 focus:outline-emerald-700"
        value={value}
        onChange={(event) => onChange(event.target.value)}
      >
        {children}
      </select>
    </label>
  )
}
