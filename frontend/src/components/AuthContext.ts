import { createContext } from 'react'
import type { AuthSession } from '../services/auth-session'
import type { LoginInput, RegistrationInput } from '../services/auth-validation'
import type { createAuthApi } from '../services/auth-api'

export interface AuthContextValue {
  session: AuthSession | null
  register(input: RegistrationInput): ReturnType<ReturnType<typeof createAuthApi>['register']>
  login(input: LoginInput): Promise<void>
  logout(): Promise<string | null>
  authenticatedFetch(path: string, init?: RequestInit): Promise<Response>
}

export const AuthContext = createContext<AuthContextValue | null>(null)
