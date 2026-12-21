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

// Matches BookPages.page_size; navigation is controlled by the server links.
export const pageSize = 8

export class CatalogError extends Error {}

function invalidResponse(): never {
  throw new CatalogError('پاسخ کتابخانه معتبر نیست.')
}

function readBook(book: Book): Book {
  if (!book || !Number.isSafeInteger(book.id) || typeof book.title !== 'string' ||
      typeof book.access_policy !== 'string' || !Object.hasOwn(access, book.access_policy)) invalidResponse()

  for (const key of ['authors', 'categories', 'publishers', 'keywords'] as const) {
    const names = book[key] ?? []
    if (!Array.isArray(names) || !names.every(name => typeof name === 'string')) invalidResponse()
    book[key] = names
  }
  for (const field of [book.description, book.language, book.isbn, book.format, book.cover_image, book.calendar_type]) {
    if (field != null && typeof field !== 'string') invalidResponse()
  }
  for (const field of [book.publication_year, book.edition_number, book.printing_number]) {
    if (field != null && !Number.isSafeInteger(field)) invalidResponse()
  }
  if (book.calendar_type && !Object.hasOwn(calendars, book.calendar_type)) invalidResponse()
  return book
}

export async function fetchShelf(request: typeof guestFetch, page: number, signal: AbortSignal): Promise<Shelf> {
  const path = page === 1 ? endpoint : `${endpoint}?page=${page}`
  const response = await request(path, { signal })
  if (response.status === 401) throw new CatalogError('نشست شما منقضی شده است. دوباره وارد شوید.')
  if (response.status === 403) throw new CatalogError('مجوز مشاهده ندارید.')
  if (!response.ok) throw new CatalogError('خطای سرور در دریافت فهرست کتاب‌ها.')

  const data: Shelf = await response.json().catch(invalidResponse)
  if (!data || !Number.isSafeInteger(data.count) || data.count < 0 || !Array.isArray(data.results) ||
      data.results.length > pageSize || data.results.length > data.count ||
      (data.count > 0 && !data.results.length)) invalidResponse()
  const totalPages = Math.ceil(data.count / pageSize)
  function checkLink(link: string | null, expectedPage: number | null) {
    if (expectedPage === null) {
      if (link !== null) invalidResponse()
      return
    }
    if (typeof link !== 'string' || !link.trim()) invalidResponse()
    try {
      const url = new URL(link, window.location.origin)
      if (url.pathname !== endpoint || Number(url.searchParams.get('page') ?? 1) !== expectedPage) invalidResponse()
    } catch { invalidResponse() }
  }
  checkLink(data.previous, page > 1 ? page - 1 : null)
  checkLink(data.next, page < totalPages ? page + 1 : null)
  const results = data.results.map(readBook)
  if (new Set(results.map(book => book.id)).size !== results.length) invalidResponse()
  return { ...data, results }
}

export async function validFile(file: File) {
  const header = new Uint8Array(await file.slice(0, 5).arrayBuffer())
  const prefix = String.fromCharCode(...header)
  return (/\.pdf$/i.test(file.name) && prefix === '%PDF-') ||
    (/\.epub$/i.test(file.name) && prefix.startsWith('PK\x03\x04'))
}
