import type { LoginInput, RegistrationInput } from './auth-validation.ts'
import type { AuthSession, AuthTokens, AuthUser } from './auth-session.ts'

export class AuthApiError extends Error {
  public readonly status: number
  public readonly payload: unknown

  constructor(message: string, status: number, payload: unknown) {
    super(message)
    this.status = status
    this.payload = payload
    this.name = 'AuthApiError'
  }
}

export interface RegisterResponse {
  message: string
  user: AuthUser
}

export interface LoginResponse {
  message: string
  tokens: AuthTokens
  user: AuthUser
}

export type Fetcher = (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>

async function readPayload(response: Response): Promise<unknown> {
  const contentType = response.headers.get('content-type') ?? ''
  if (!contentType.includes('application/json')) {
    const text = await response.text()
    return text ? { detail: text } : null
  }
  try {
    return await response.json()
  } catch {
    return null
  }
}

function ensureTokenPair(value: unknown): AuthTokens {
  if (
    !value ||
    typeof value !== 'object' ||
    typeof (value as AuthTokens).access !== 'string' ||
    typeof (value as AuthTokens).refresh !== 'string'
  ) {
    throw new AuthApiError('Invalid token response', 502, value)
  }
  return value as AuthTokens
}

function registrationPayload(input: RegistrationInput) {
  return {
    first_name: input.first_name.trim(),
    last_name: input.last_name.trim(),
    username: input.username.trim().toLocaleLowerCase(),
    email: input.email.trim().toLocaleLowerCase(),
    ...(input.phone_number.trim()
      ? {
          phone_country: input.phone_country.trim().toUpperCase(),
          phone_number: input.phone_number.trim(),
        }
      : {}),
    password: input.password,
    password_confirm: input.password_confirm,
  }
}

export function createAuthApi(baseUrl: string, fetcher: Fetcher = fetch) {
  let refreshInFlight: Promise<AuthTokens> | null = null

  function resolveUrl(path: string): URL {
    const origin = baseUrl.trim()
    if (!origin) throw new Error('VITE_API_BASE_URL is not configured')
    return new URL(path.replace(/^\/+/, ''), `${origin.replace(/\/+$/, '')}/`)
  }

  async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
    const headers = new Headers(init.headers)
    headers.set('Accept', 'application/json')
    if (init.body && !headers.has('Content-Type')) {
      headers.set('Content-Type', 'application/json')
    }

    const response = await fetcher(resolveUrl(path), { ...init, headers })
    const payload = await readPayload(response)
    if (!response.ok) {
      throw new AuthApiError('Authentication request failed', response.status, payload)
    }
    return payload as T
  }

  function refreshTokens(refresh: string): Promise<AuthTokens> {
    if (!refreshInFlight) {
      refreshInFlight = request<unknown>('api/auth/token/refresh/', {
        method: 'POST',
        body: JSON.stringify({ refresh }),
      })
        .then(ensureTokenPair)
        .finally(() => {
          refreshInFlight = null
        })
    }
    return refreshInFlight
  }

  async function authorizedFetch(
    path: string,
    init: RequestInit,
    session: AuthSession,
    onSessionUpdated: (session: AuthSession) => void,
    onSessionExpired: () => void,
  ): Promise<Response> {
    const sendWithToken = (access: string) => {
      const headers = new Headers(init.headers)
      headers.set('Authorization', `Bearer ${access}`)
      return fetcher(resolveUrl(path), { ...init, headers })
    }

    const firstResponse = await sendWithToken(session.tokens.access)
    if (firstResponse.status !== 401) return firstResponse

    let rotatedTokens: AuthTokens
    try {
      rotatedTokens = await refreshTokens(session.tokens.refresh)
    } catch (error) {
      onSessionExpired()
      throw error
    }

    const updatedSession = { ...session, tokens: rotatedTokens }
    onSessionUpdated(updatedSession)
    const retryResponse = await sendWithToken(rotatedTokens.access)
    if (retryResponse.status === 401) onSessionExpired()
    return retryResponse
  }

  return {
    register(input: RegistrationInput) {
      return request<RegisterResponse>('api/auth/register/', {
        method: 'POST',
        body: JSON.stringify(registrationPayload(input)),
      })
    },
    login(input: LoginInput) {
      return request<LoginResponse>('api/auth/login/', {
        method: 'POST',
        body: JSON.stringify({
          identifier: input.identifier.trim().toLocaleLowerCase(),
          password: input.password,
        }),
      }).then((result) => ({ ...result, tokens: ensureTokenPair(result.tokens) }))
    },
    logout(tokens: AuthTokens) {
      return request<{ message: string }>('api/auth/logout/', {
        method: 'POST',
        headers: { Authorization: `Bearer ${tokens.access}` },
        body: JSON.stringify({ refresh: tokens.refresh }),
      })
    },
    refreshTokens,
    authorizedFetch,
  }
}
