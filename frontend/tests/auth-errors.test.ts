import assert from 'node:assert/strict'
import test from 'node:test'
import { AuthApiError } from '../src/services/auth-api.ts'
import { authErrorMessage, authLogoutErrorMessage, fieldErrorsFromApi } from '../src/services/auth-errors.ts'

test('duplicate backend email errors are mapped to Persian', () => {
  const error = new AuthApiError('failed', 400, {
    email: ['A user with this email already exists.'],
  })

  assert.equal(authErrorMessage(error), 'این ایمیل قبلاً ثبت شده است.')
  assert.equal(fieldErrorsFromApi(error).email, 'این ایمیل قبلاً ثبت شده است.')
})

test('duplicate backend usernames are mapped to Persian', () => {
  const error = new AuthApiError('failed', 400, {
    username: ['A user with this username already exists.'],
  })

  assert.equal(authErrorMessage(error), 'این نام کاربری قبلاً استفاده شده است.')
  assert.equal(fieldErrorsFromApi(error).username, 'این نام کاربری قبلاً استفاده شده است.')
})

test('invalid login and throttled login receive distinct Persian messages', () => {
  assert.equal(authErrorMessage(new AuthApiError('failed', 401, {})), 'نام کاربری یا رمز عبور اشتباه است.')
  assert.equal(authErrorMessage(new AuthApiError('failed', 429, {})), 'تعداد تلاش‌های ناموفق بیش از حد مجاز است. ۱۵ دقیقه دیگر دوباره تلاش کنید.')
})

test('network and server failures never expose technical exceptions', () => {
  assert.equal(authErrorMessage(new TypeError('fetch failed')), 'ارتباط با سرور برقرار نشد. لطفاً اتصال اینترنت خود را بررسی و دوباره تلاش کنید.')
  assert.equal(authErrorMessage(new AuthApiError('stack trace', 500, {})), 'خطایی در سرور رخ داده است. لطفاً کمی بعد دوباره تلاش کنید.')
  assert.equal(authErrorMessage(new Error('secret stack trace')), 'خطایی رخ داد. لطفاً دوباره تلاش کنید.')
})

test('registration and login rate limits use different Persian guidance', () => {
  const error = new AuthApiError('rate limited', 429, { detail: 'Too many requests' })
  assert.equal(
    authErrorMessage(error, 'login'),
    'تعداد تلاش‌های ناموفق بیش از حد مجاز است. ۱۵ دقیقه دیگر دوباره تلاش کنید.',
  )
  assert.equal(
    authErrorMessage(error, 'register'),
    'تعداد درخواست‌های ثبت‌نام بیش از حد مجاز است. یک ساعت دیگر دوباره تلاش کنید.',
  )
})

test('logout errors explain when the backend did not confirm invalidation', () => {
  assert.match(authLogoutErrorMessage(new TypeError('fetch failed')), /ارتباط با سرور برقرار نشد/)
  assert.match(authLogoutErrorMessage(new AuthApiError('failed', 503, null)), /خطایی در سرور رخ داد/)
  assert.match(authLogoutErrorMessage(new AuthApiError('failed', 401, null)), /نشست سرور معتبر نبود/)
  assert.match(authLogoutErrorMessage(new TypeError('fetch failed')), /اطلاعات ورود این مرورگر پاک شد/)
})
