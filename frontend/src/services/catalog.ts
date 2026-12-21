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
  totalPages: number
  next: number | null
  previous: number | null
  results: Book[]
}

// BookPages.page_size is fixed; the API does not include a page count.
const pageSize = 8
const invalidResponse = 'پاسخ کتابخانه معتبر نیست.'
export class CatalogError extends Error {}

function readBook(book: Book): Book {
  if (!book || !Number.isSafeInteger(book.id) || book.id < 1 ||
      typeof book.title !== 'string' || !book.title.trim() ||
      typeof book.access_policy !== 'string' || !Object.hasOwn(access, book.access_policy)) {
    throw new Error(invalidResponse)
  }
  for (const field of ['authors', 'categories', 'publishers', 'keywords'] as const) {
    const values = book[field] ?? []
    if (!Array.isArray(values) || values.some(value => typeof value !== 'string')) throw new Error(invalidResponse)
    book[field] = values
  }
  for (const value of [book.description, book.language, book.isbn, book.format, book.cover_image]) {
    if (value != null && typeof value !== 'string') throw new Error(invalidResponse)
  }
  for (const value of [book.publication_year, book.edition_number, book.printing_number]) {
    if (value != null && !Number.isSafeInteger(value)) throw new Error(invalidResponse)
  }
  if (book.calendar_type && !Object.hasOwn(calendars, book.calendar_type)) throw new Error(invalidResponse)
  return book
}

function linkedPage(link: unknown, expected: number): number | null {
  if (link === null) return null
  if (typeof link !== 'string') throw new Error(invalidResponse)
  const url = new URL(link, window.location.origin)
  if (!url.pathname.endsWith(endpoint) || Number(url.searchParams.get('page') ?? 1) !== expected) {
    throw new Error(invalidResponse)
  }
  return expected
}

export async function fetchShelf(request: typeof guestFetch, page: number, signal: AbortSignal): Promise<Shelf> {
  const response = await request(page === 1 ? endpoint : `${endpoint}?page=${page}`, { signal })
  if (response.status === 401) throw new CatalogError('نشست شما معتبر نیست. دوباره وارد شوید.')
  if (response.status === 403) throw new CatalogError('مجوز مشاهده ندارید.')
  if (!response.ok) throw new CatalogError('خطای سرور در دریافت فهرست کتاب‌ها.')

  try {
    const { count, results, next, previous } = await response.json()
    if (!Number.isSafeInteger(count) || count < 0 || !Array.isArray(results) ||
        results.length !== Math.min(pageSize, count - (page - 1) * pageSize)) throw new Error(invalidResponse)
    const totalPages = Math.ceil(count / pageSize)
    if ((next !== null) !== (page < totalPages) || (previous !== null) !== (page > 1)) throw new Error(invalidResponse)
    const books: Book[] = results.map(readBook)
    if (new Set(books.map(book => book.id)).size !== books.length) throw new Error(invalidResponse)
    return {
      count, totalPages, results: books,
      next: linkedPage(next, page + 1), previous: linkedPage(previous, page - 1),
    }
  } catch {
    throw new CatalogError(invalidResponse)
  }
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
