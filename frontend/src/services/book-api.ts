import type { AuthContextValue } from '../components/AuthContext'
import { endpoint } from './catalog'

export const bookMessages = {
  invalid: 'لطفاً اطلاعات واردشده را بررسی و اصلاح کنید.',
  duplicate: 'این فایل یا کتاب قبلاً در سامانه ثبت شده است.',
  format: 'فرمت فایل مجاز نیست. لطفاً یک فایل PDF یا EPUB انتخاب کنید.',
  denied: 'شما اجازه ثبت کتاب جدید را ندارید.',
  expired: 'نشست شما منقضی شده است. لطفاً دوباره وارد شوید.',
  size: 'حجم فایل‌های انتخاب‌شده از حد مجاز سرور بیشتر است.',
  network: 'ارتباط با سرور برقرار نشد. لطفاً اتصال اینترنت خود را بررسی کنید.',
  server: 'خطایی در سرور رخ داده است. لطفاً دوباره تلاش کنید.',
  unknown: 'ثبت کتاب با مشکل مواجه شد. لطفاً دوباره تلاش کنید.',
}

function failure(message: string, fields: Record<string, string> = {}) {
  return { message, fields }
}

function validationFailure(payload: Record<string, unknown>, data: FormData) {
  const fields: Record<string, string> = {}
  for (const [name, value] of Object.entries(payload)) {
    if (!data.has(name)) continue
    const detail = Array.isArray(value) ? value[0] : value
    if (name === 'file' && detail === 'فایل PDF یا EPUB معتبر انتخاب کنید.') fields[name] = bookMessages.format
    else if (name === 'cover_image') fields[name] = 'تصویر معتبر JPEG، PNG یا WebP انتخاب کنید.'
    else if (name === 'keywords') fields[name] = 'هر کلیدواژه حداکثر ۱۰۰ نویسه است.'
    else if (name === 'calendar_type') fields[name] = 'سال و تقویم را با هم وارد کنید.'
    else if (name === 'required_plan_level') fields[name] = 'سطح طرح اشتراک را بررسی کنید.'
    else fields[name] = 'مقدار این بخش معتبر نیست.'
  }
  return failure(bookMessages.invalid, fields)
}

export async function createBook(request: AuthContextValue['authenticatedFetch'], data: FormData) {
  let response: Response
  try {
    response = await request(endpoint, { method: 'POST', body: data })
  } catch (error) {
    return failure(error instanceof TypeError ? bookMessages.network : bookMessages.unknown)
  }
  if (response.status === 401) return failure(bookMessages.expired)
  if (response.status === 403) return failure(bookMessages.denied)
  if (response.status === 413) return failure(bookMessages.size)
  if (response.status >= 500) return failure(bookMessages.server)

  const body = await response.json().catch(() => null)
  if (response.status === 201 && Number.isSafeInteger(body?.id) && body.id > 0 &&
      typeof body.title === 'string' && body.title.trim()) return null
  if (response.status === 409 && body?.detail === 'این فایل قبلاً ثبت شده است.') {
    return failure(bookMessages.duplicate, { file: bookMessages.duplicate })
  }
  if (response.status === 400 && body && typeof body === 'object') return validationFailure(body, data)
  return failure(bookMessages.unknown)
}
