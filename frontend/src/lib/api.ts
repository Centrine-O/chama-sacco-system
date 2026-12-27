/** The logged-in person, as the API describes them. */
export type User = {
  id: number
  full_name: string
  phone: string
  is_system_admin: boolean
}

/** A failed API call. The message is safe to show on the page. */
export class ApiError extends Error {
  /** HTTP status code, or 0 if the server could not be reached. */
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

/** Call our API. Throws ApiError if anything goes wrong. */
export async function api<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, 'Cannot reach the server. Check your connection and try again.')
  }

  if (!response.ok) throw new ApiError(response.status, await readErrorMessage(response))
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

/** Text to show on the page when something fails. */
export function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : 'Something went wrong. Please try again.'
}

async function readErrorMessage(response: Response): Promise<string> {
  const data: { detail?: unknown } | null = await response.json().catch(() => null)
  return typeof data?.detail === 'string'
    ? data.detail
    : 'The server could not complete that. Please try again.'
}
