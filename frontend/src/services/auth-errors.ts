import { AuthApiError } from './auth-api.ts'

export type AuthFormField =
  | 'first_name'
  | 'last_name'
  | 'username'
  | 'email'
  | 'phone_country'
  | 'phone_number'
  | 'password'
  | 'password_confirm'
  | 'identifier'

const fallbackMessage = 'خطایی رخ داد. لطفاً دوباره تلاش کنید.'
const networkMessage = 'ارتباط با سرور برقرار نشد. لطفاً اتصال اینترنت خود را بررسی و دوباره تلاش کنید.'
const serverMessage = 'خطایی در سرور رخ داده است. لطفاً کمی بعد دوباره تلاش کنید.'

function firstMessage(value: unknown): string | undefined {
  if (typeof value === 'string') return value
  if (Array.isArray(value)) return value.find((item) => typeof item === 'string')
  return undefined
}

function normalizedText(value: unknown): string {
  return (firstMessage(value) ?? '').trim().toLocaleLowerCase()
}

function translatedFieldError(field: string, value: unknown): string {
  const message = normalizedText(value)
  if (field === 'email' && /already exists|already registered|unique/.test(message)) {
    return 'این ایمیل قبلاً ثبت شده است.'
  }
  if (field === 'username' && /already exists|already taken|unique/.test(message)) {
    return 'این نام کاربری قبلاً استفاده شده است.'
  }
  if (field === 'email') return 'ایمیل واردشده معتبر نیست یا قبلاً ثبت شده است.'
  if (field === 'username') return 'نام کاربری معتبر نیست یا قبلاً استفاده شده است.'
  if (field === 'password' && /8|short|length/.test(message)) {
    return 'رمز عبور باید حداقل ۸ کاراکتر باشد.'
  }
  if (field === 'password_confirm') return 'تکرار رمز عبور با رمز عبور یکسان نیست.'
  if (field === 'phone_number' || field === 'phone_country') {
    return 'شماره تلفن یا کد کشور معتبر نیست.'
  }
  return 'اطلاعات واردشده معتبر نیست.'
}

export function fieldErrorsFromApi(error: unknown): Partial<Record<AuthFormField, string>> {
  if (!(error instanceof AuthApiError) || !error.payload || typeof error.payload !== 'object') {
    return {}
  }
  const result: Partial<Record<AuthFormField, string>> = {}
  for (const [field, value] of Object.entries(error.payload)) {
    if (['first_name', 'last_name', 'username', 'email', 'phone_country', 'phone_number', 'password', 'password_confirm', 'identifier'].includes(field)) {
      result[field as AuthFormField] = translatedFieldError(field, value)
    }
  }
  return result
}

export function authLogoutErrorMessage(error: unknown): string {
  const localClearance = 'اطلاعات ورود این مرورگر پاک شد.'
  if (error instanceof TypeError) {
    return `${networkMessage} خروج از سرور تأیید نشد؛ ${localClearance}`
  }
  if (error instanceof AuthApiError && error.status >= 500) {
    return `${serverMessage} خروج از سرور تأیید نشد؛ ${localClearance}`
  }
  if (error instanceof AuthApiError && error.status === 401) {
    return `نشست سرور معتبر نبود؛ ${localClearance}`
  }
  return `خروج از سرور تأیید نشد؛ ${localClearance}`
}

export type AuthErrorContext = 'login' | 'register' | 'general'

export function authErrorMessage(error: unknown, context: AuthErrorContext = 'general'): string {
  if (error instanceof TypeError) return networkMessage
  if (!(error instanceof AuthApiError)) return fallbackMessage
  if (error.status === 401) {
    const payload = error.payload as { code?: unknown } | null
    if (payload && payload.code === 'token_not_valid') {
      return 'نشست شما منقضی شده است. لطفاً دوباره وارد شوید.'
    }
    return 'نام کاربری یا رمز عبور اشتباه است.'
  }
  if (error.status === 429) {
    return context === 'register'
      ? 'تعداد درخواست‌های ثبت‌نام بیش از حد مجاز است. یک ساعت دیگر دوباره تلاش کنید.'
      : 'تعداد تلاش‌های ناموفق بیش از حد مجاز است. ۱۵ دقیقه دیگر دوباره تلاش کنید.'
  }
  if (error.status >= 500) return serverMessage

  const payload = error.payload as Record<string, unknown> | null
  if (payload && typeof payload === 'object') {
    if (typeof payload.detail === 'string' && payload.detail.toLocaleLowerCase().includes('blacklisted')) {
      return 'نشست شما منقضی شده است. لطفاً دوباره وارد شوید.'
    }
    for (const [field, value] of Object.entries(payload)) {
      if (field === 'email' && /already exists|already registered|unique/.test(normalizedText(value))) {
        return 'این ایمیل قبلاً ثبت شده است.'
      }
      if (field === 'username' && /already exists|already taken|unique/.test(normalizedText(value))) {
        return 'این نام کاربری قبلاً استفاده شده است.'
      }
    }
  }
  return 'اطلاعات واردشده معتبر نیست. لطفاً موارد را بررسی کنید.'
}
