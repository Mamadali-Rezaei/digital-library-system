import type { AuthSession } from './auth-session'

export const access = {
  PUBLIC: 'عمومی', REGISTERED: 'کاربران واردشده', SUBSCRIPTION: 'اشتراکی', CONFIDENTIAL: 'محرمانه',
}
export const calendars = { JALALI: 'شمسی', GREGORIAN: 'میلادی' }
export const endpoint = '/api/resources/'
export const canCreate = (session: AuthSession | null) =>
  session?.user.role.code === 'LIBRARIAN' || session?.user.role.code === 'SYSTEM_ADMIN'

export interface Book {
  id: number
  title: string
  authors: string[]
  categories: string[]
  publishers: string[]
  keywords: string[]
  language: string
  description: string
  isbn: string | null
  edition_number: number | null
  printing_number: number | null
  publication_year: number | null
  calendar_type: keyof typeof calendars | null
  access_policy: keyof typeof access
  cover_image: string | null
  format: string | null
}

export interface Shelf {
  count: number
  next: string | null
  previous: string | null
  results: Book[]
}

export function guestFetch(path: string, init?: RequestInit) {
  return fetch(new URL(path, import.meta.env.VITE_API_BASE_URL?.trim() || window.location.origin), init)
}

export async function validFile(file: File) {
  const header = new Uint8Array(await file.slice(0, 5).arrayBuffer())
  const prefix = String.fromCharCode(...header)
  return (/\.pdf$/i.test(file.name) && prefix === '%PDF-') ||
    (/\.epub$/i.test(file.name) && prefix.startsWith('PK\x03\x04'))
}
