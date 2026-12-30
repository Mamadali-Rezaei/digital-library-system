import type { AuthContextValue } from '../components/AuthContext'
import { endpoint, guestFetch } from './catalog'

export interface Author { id: number; name: string }
export interface Category extends Author { parent_category: number | null }

interface CreatedBook {
  resource_id: number
  edition_id: number
  file_version_id: number | null
  message: string
  title: string
  publication_status: 'DRAFT' | 'PUBLISHED'
}

export const bookMessages = {
  invalid: 'لطفاً اطلاعات واردشده را بررسی و اصلاح کنید.',
  format: 'فرمت فایل مجاز نیست. لطفاً یک فایل PDF یا EPUB انتخاب کنید.',
  denied: 'شما اجازه ثبت کتاب جدید را ندارید.',
  expired: 'نشست شما منقضی شده است. لطفاً دوباره وارد شوید.',
  size: 'حجم فایل‌های انتخاب‌شده از حد مجاز سرور بیشتر است.',
  network: 'ارتباط با سرور برقرار نشد. لطفاً اتصال اینترنت خود را بررسی کنید.',
  server: 'خطایی در سرور رخ داده است. لطفاً دوباره تلاش کنید.',
  unknown: 'ثبت کتاب با مشکل مواجه شد. لطفاً دوباره تلاش کنید.',
}

export async function fetchLookups(signal: AbortSignal) {
  async function load<T extends Author>(path: string): Promise<T[]> {
    const response = await guestFetch(path, { signal })
    const body = await response.json().catch(() => null)
    if (!response.ok || !Array.isArray(body) || !body.every(item =>
      Number.isSafeInteger(item?.id) && item.id > 0 && typeof item.name === 'string')) {
      throw new Error(messages(body)[0] || 'دریافت اطلاعات فرم ممکن نشد.')
    }
    return body
  }
  const [authors, categories] = await Promise.all([
    load<Author>('/api/authors/'), load<Category>('/api/categories/'),
  ])
  return { authors, categories }
}

function messages(value: unknown): string[] {
  if (typeof value === 'string' && value.trim()) return [value]
  if (value && typeof value === 'object') {
    return Object.entries(value).flatMap(([key, item]) => key === 'code' ? [] : messages(item))
  }
  return []
}

export type FieldErrors = Record<string, string[]>

function failure(message: string, fields: FieldErrors = {}) {
  return { message, fields }
}

export async function createBook(request: AuthContextValue['authenticatedFetch'], data: FormData, controls: HTMLFormControlsCollection) {
  let response: Response
  try {
    response = await request(endpoint, { method: 'POST', body: data })
  } catch (error) {
    return failure(error instanceof TypeError ? bookMessages.network : bookMessages.unknown)
  }
  const body = await response.json().catch(() => null)
  if (response.status === 201) {
    const created: CreatedBook = body
    if (Number.isSafeInteger(created?.resource_id) && created.resource_id > 0 &&
        Number.isSafeInteger(created.edition_id) && created.edition_id > 0 &&
        (created.file_version_id === null || Number.isSafeInteger(created.file_version_id)) &&
        (created.publication_status === 'DRAFT' || created.publication_status === 'PUBLISHED')) return created
    return failure(bookMessages.unknown)
  }
  if (response.status === 400 && body && typeof body === 'object') {
    const fields: FieldErrors = {}
    const general: string[] = []
    for (const [name, value] of Object.entries(body)) {
      if (name === 'code') continue
      const errors = messages(value)
      if (errors.length && controls.namedItem(name)) fields[name] = errors
      else general.push(...errors)
    }
    if (general.length || Object.keys(fields).length) return failure(general.join('\n'), fields)
  }
  if (response.status === 409 && body?.code === 'duplicate_file' && messages(body.detail).length) {
    return failure('', { file: messages(body.detail) })
  }
  const message = messages(body).join('\n')
  if (message) return failure(message)
  if (response.status === 400) return failure(bookMessages.invalid)
  if (response.status === 401) return failure(bookMessages.expired)
  if (response.status === 403) return failure(bookMessages.denied)
  if (response.status === 404) return failure('منبع موردنظر پیدا نشد.')
  if (response.status === 413) return failure(bookMessages.size)
  if (response.status >= 500) return failure(bookMessages.server)
  return failure(bookMessages.unknown)
}
