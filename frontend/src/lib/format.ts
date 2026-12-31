/** 125050 becomes "KES 1,250.50". */
export function formatCents(cents: number): string {
  const shillings = Math.floor(cents / 100).toLocaleString('en-KE')
  return `KES ${shillings}.${String(cents % 100).padStart(2, '0')}`
}

/** "2027-01-05" becomes "5 Jan 2027". */
export function formatDate(isoDate: string): string {
  return new Date(`${isoDate}T00:00:00`).toLocaleDateString('en-KE', { dateStyle: 'medium' })
}

/** Today in the person's own time zone, as a date box needs it. */
export function today(): string {
  const now = new Date()
  const month = String(now.getMonth() + 1).padStart(2, '0')
  return `${now.getFullYear()}-${month}-${String(now.getDate()).padStart(2, '0')}`
}
