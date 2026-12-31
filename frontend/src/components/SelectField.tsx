import type { ReactNode } from 'react'

type SelectFieldProps = {
  label: string
  value: string
  onChange: (value: string) => void
  required?: boolean
  children: ReactNode
}

/** A labelled drop-down list. */
export default function SelectField({ label, value, onChange, required, children }: SelectFieldProps) {
  return (
    <label className="block text-sm font-medium">
      {label}
      <select
        className="mt-1 w-full rounded-md border border-stone-400 bg-white px-3 py-2 focus:border-emerald-700 focus:outline-2 focus:outline-emerald-700"
        required={required}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      >
        {children}
      </select>
    </label>
  )
}
