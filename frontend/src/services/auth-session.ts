export interface AuthUser {
  id: number | string
  first_name: string
  last_name: string
  username: string
  email: string
  phone_number?: string
  role: {
    name: string
    code: string
  }
}

export interface AuthTokens {
  access: string
  refresh: string
}

export interface AuthSession {
  tokens: AuthTokens
  user: AuthUser
}

export interface StorageLike {
  getItem(key: string): string | null
  setItem(key: string, value: string): void
  removeItem(key: string): void
}

const SESSION_KEY = 'github-guide.auth.v1'

function defaultStorage(): StorageLike | undefined {
  try {
    return typeof window === 'undefined' ? undefined : window.sessionStorage
  } catch {
    return undefined
  }
}

function isAuthSession(value: unknown): value is AuthSession {
  if (!value || typeof value !== 'object') return false
  const candidate = value as Partial<AuthSession>
  return Boolean(
    candidate.tokens &&
      typeof candidate.tokens.access === 'string' &&
      candidate.tokens.access &&
      typeof candidate.tokens.refresh === 'string' &&
      candidate.tokens.refresh &&
      candidate.user &&
      typeof candidate.user.username === 'string' &&
      typeof candidate.user.first_name === 'string' &&
      typeof candidate.user.last_name === 'string' &&
      typeof candidate.user.role?.code === 'string',
  )
}

export function readAuthSession(storage = defaultStorage()): AuthSession | null {
  if (!storage) return null
  try {
    const serialized = storage.getItem(SESSION_KEY)
    if (!serialized) return null
    const value: unknown = JSON.parse(serialized)
    if (isAuthSession(value)) return value
    storage.removeItem(SESSION_KEY)
  } catch {
    try {
      storage.removeItem(SESSION_KEY)
    } catch {
      // Storage can be unavailable in privacy-restricted browser contexts.
    }
  }
  return null
}

export function writeAuthSession(session: AuthSession, storage = defaultStorage()): void {
  try {
    storage?.setItem(SESSION_KEY, JSON.stringify(session))
  } catch {
    // Keep the in-memory session usable when browser storage is blocked.
  }
}

export function clearAuthSession(storage = defaultStorage()): void {
  try {
    storage?.removeItem(SESSION_KEY)
  } catch {
    // Clearing in-memory authentication must not depend on storage availability.
  }
}
