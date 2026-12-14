import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type PropsWithChildren,
} from 'react'
import { AuthContext } from './AuthContext'
import { createAuthApi } from '../services/auth-api'
import { authLogoutErrorMessage } from '../services/auth-errors'
import type { LoginInput, RegistrationInput } from '../services/auth-validation'
import {
  clearAuthSession,
  readAuthSession,
  writeAuthSession,
  type AuthSession,
} from '../services/auth-session'

function accessTokenExpiry(token: string): number | null {
  try {
    const payload = token.split('.')[1]
    if (!payload) return null
    const normalized = payload.replace(/-/g, '+').replace(/_/g, '/')
    const decoded = JSON.parse(atob(normalized)) as { exp?: unknown }
    return typeof decoded.exp === 'number' ? decoded.exp * 1000 : null
  } catch {
    return null
  }
}

export function AuthProvider({ children }: PropsWithChildren) {
  const api = useMemo(
    () => createAuthApi(import.meta.env.VITE_API_BASE_URL?.trim() || window.location.origin),
    [],
  )
  const [session, setSession] = useState<AuthSession | null>(() => readAuthSession())
  const sessionRef = useRef(session)

  const applySession = useCallback((next: AuthSession | null) => {
    sessionRef.current = next
    if (next) writeAuthSession(next)
    else clearAuthSession()
    setSession(next)
  }, [])

  const refreshSession = useCallback(async () => {
    const current = sessionRef.current
    if (!current) return
    try {
      const tokens = await api.refreshTokens(current.tokens.refresh)
      if (sessionRef.current?.tokens.refresh !== current.tokens.refresh) return
      applySession({ ...current, tokens })
    } catch {
      if (sessionRef.current?.tokens.refresh === current.tokens.refresh) {
        applySession(null)
      }
    }
  }, [api, applySession])

  useEffect(() => {
    if (!session) return
    const expiresAt = accessTokenExpiry(session.tokens.access)
    if (expiresAt === null) return
    const delay = Math.max(0, expiresAt - Date.now() - 60_000)
    const timer = window.setTimeout(() => void refreshSession(), delay)
    return () => window.clearTimeout(timer)
  }, [session, refreshSession])

  const register = useCallback(
    (input: RegistrationInput) => api.register(input),
    [api],
  )

  const login = useCallback(
    async (input: LoginInput) => {
      const response = await api.login(input)
      applySession({ tokens: response.tokens, user: response.user })
    },
    [api, applySession],
  )

  const logout = useCallback(async () => {
    const current = sessionRef.current
    if (!current) return null
    let errorMessage: string | null = null
    try {
      await api.logout(current.tokens)
    } catch (error) {
      errorMessage = authLogoutErrorMessage(error)
    } finally {
      if (sessionRef.current?.tokens.refresh === current.tokens.refresh) {
        applySession(null)
      }
    }
    return errorMessage
  }, [api, applySession])

  const authenticatedFetch = useCallback(
    async (path: string, init: RequestInit = {}) => {
      const current = sessionRef.current
      if (!current) throw new Error('Authentication is required')
      return api.authorizedFetch(
        path,
        init,
        current,
        (nextSession) => {
          if (sessionRef.current?.tokens.refresh === current.tokens.refresh) {
            applySession(nextSession)
          }
        },
        () => {
          if (sessionRef.current?.tokens.refresh === current.tokens.refresh) {
            applySession(null)
          }
        },
      )
    },
    [api, applySession],
  )

  const value = useMemo(
    () => ({ session, register, login, logout, authenticatedFetch }),
    [session, register, login, logout, authenticatedFetch],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}