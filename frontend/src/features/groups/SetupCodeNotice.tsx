type SetupCodeNoticeProps = {
  title: string
  personName: string
  phone: string
  /** Null if the person already had an account. */
  setupCode: string | null
}

/** Shows a new person's one-time setup code to the officer who added them. */
export default function SetupCodeNotice(props: SetupCodeNoticeProps) {
  const { title, personName, phone, setupCode } = props

  return (
    <div role="status" className="mt-6 rounded-md border border-emerald-700 bg-emerald-50 p-4">
      <p className="font-medium">{title}</p>
      {setupCode ? (
        <>
          <p className="mt-2 text-sm">
            Give this setup code to {personName} ({phone}). They need it to choose a password.
          </p>
          <p className="mt-3 font-mono text-2xl font-semibold">{setupCode}</p>
          <p className="mt-3 text-sm">
            Copy it now, because it will not be shown again. It works for 7 days.
          </p>
        </>
      ) : (
        <p className="mt-2 text-sm">
          {personName} ({phone}) already has an account, so no setup code is needed.
        </p>
      )}
    </div>
  )
}
