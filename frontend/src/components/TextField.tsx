import type { ComponentProps } from 'react'

type TextFieldProps = Omit<ComponentProps<'input'>, 'onChange' | 'value' | 'className'> & {
  label: string
  value: string
  onChange: (value: string) => void
}

/** A labelled text box, used by every form. */
export default function TextField({ label, onChange, ...inputProps }: TextFieldProps) {
  return (
    <label className="block text-sm font-medium">
      {label}
      <input
        {...inputProps}
        className="mt-1 w-full rounded-md border border-stone-400 bg-white px-3 py-2 focus:border-emerald-700 focus:outline-2 focus:outline-emerald-700"
        onChange={(event) => onChange(event.target.value)}
      />
    </label>
  )
}
