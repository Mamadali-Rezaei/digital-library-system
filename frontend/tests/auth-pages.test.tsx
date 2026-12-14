// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { MemoryRouter } from 'react-router-dom'
import App from '../src/App'
import { AuthProvider } from '../src/components/AuthProvider'
import { readAuthSession } from '../src/services/auth-session'

const user = {
  id: 8,
  first_name: 'Sara',
  last_name: 'Ahmadi',
  username: 'sara_ahmadi',
  email: 'sara@example.com',
  role: { name: 'Normal User', code: 'NORMAL_USER' },
}
const loginResponse = {
  message: 'ok',
  tokens: { access: 'access-1', refresh: 'refresh-1' },
  user,
}

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>
        <App />
      </AuthProvider>
    </MemoryRouter>,
  )
}

async function fillValidRegistration() {
  const user = userEvent.setup()
  await user.type(screen.getByLabelText('نام'), ' Sara ')
  await user.type(screen.getByLabelText('نام خانوادگی'), 'Ahmadi')
  await user.type(screen.getByLabelText('نام کاربری'), ' Sara_A ')
  await user.type(screen.getByLabelText('ایمیل'), ' SARA@EXAMPLE.COM ')
  await user.type(screen.getByLabelText('رمز عبور', { selector: 'input' }), 'StrongPass123!')
  await user.type(screen.getByLabelText('تکرار رمز عبور'), 'StrongPass123!')
  return user
}

describe('authentication pages', () => {
  it('renders a library-management home instead of Git/GitHub guide content', () => {
    renderAt('/')

    expect(screen.getByRole('heading', { name: /کتابخانهٔ دیجیتال/ })).toBeTruthy()
    expect(screen.getByRole('link', { name: 'ورود' })).toBeTruthy()
    expect(screen.queryByText(/GitHub|راهنمای Git/i)).toBeNull()
  })

  it('offers selectable countries with their dialing codes', async () => {
    renderAt('/register')
    const user = userEvent.setup()
    const selector = screen.getByLabelText('کشور و پیش‌شماره') as HTMLSelectElement

    expect(selector.tagName).toBe('SELECT')
    expect(selector.options.length).toBeGreaterThan(200)
    expect([...selector.options].some((option) => option.value === 'IR' && option.textContent?.includes('+98'))).toBe(true)
    expect(selector.querySelector('option[value="AC"]')?.textContent).toContain('+247')
    expect(selector.querySelector('option[value="TA"]')?.textContent).toContain('+290')
    expect(selector.querySelector('option[value="XK"]')?.textContent).toContain('+383')

    await user.selectOptions(selector, 'US')
    expect(selector.value).toBe('US')
    expect(selector.selectedOptions[0].textContent).toContain('+1')
  })

  beforeEach(() => {
    sessionStorage.clear()
    vi.stubEnv('VITE_API_BASE_URL', 'https://api.example.test')
  })

  afterEach(() => {
    cleanup()
    vi.unstubAllGlobals()
    vi.unstubAllEnvs()
  })

  it('shows accessible required-field validation on registration', async () => {
    renderAt('/register')
    await userEvent.setup().click(screen.getByRole('button', { name: 'ثبت‌نام' }))

    expect(await screen.findByText('وارد کردن نام الزامی است.')).toBeTruthy()
    expect(screen.getByText('وارد کردن ایمیل الزامی است.')).toBeTruthy()
  })

  it('validates password length and confirmation before sending registration', async () => {
    renderAt('/register')
    const user = userEvent.setup()
    await user.type(screen.getByLabelText('نام'), 'Sara')
    await user.type(screen.getByLabelText('نام خانوادگی'), 'Ahmadi')
    await user.type(screen.getByLabelText('نام کاربری'), 'sara')
    await user.type(screen.getByLabelText('ایمیل'), 'sara@example.com')
    await user.type(screen.getByLabelText('رمز عبور', { selector: 'input' }), 'short')
    await user.type(screen.getByLabelText('تکرار رمز عبور'), 'different')
    await user.click(screen.getByRole('button', { name: 'ثبت‌نام' }))

    expect(screen.getByText('رمز عبور باید حداقل ۸ کاراکتر باشد.')).toBeTruthy()
    expect(screen.getByText('تکرار رمز عبور با رمز عبور یکسان نیست.')).toBeTruthy()
  })

  it('reveals only the selected registration password field', async () => {
    renderAt('/register')
    const user = userEvent.setup()
    const password = screen.getByLabelText('رمز عبور', { selector: 'input' })
    const confirmation = screen.getByLabelText('تکرار رمز عبور', { selector: 'input' })

    await user.click(screen.getAllByRole('button', { name: 'نمایش رمز عبور' })[0])

    expect(password).toHaveProperty('type', 'text')
    expect(confirmation).toHaveProperty('type', 'password')
  })

  it('submits registration with normalized fields and redirects to login', async () => {
    vi.stubEnv('VITE_API_BASE_URL', '')
    const fetchMock = vi.fn(async () => jsonResponse({ message: 'created', user }, 201))
    vi.stubGlobal('fetch', fetchMock)
    renderAt('/register')
    const user = await fillValidRegistration()
    await user.selectOptions(screen.getByLabelText('کشور و پیش‌شماره'), 'US')
    await user.type(screen.getByLabelText('شماره تلفن (اختیاری)'), '۲۰۲ ۵۵۵-۰۱۹۸')
    await user.click(screen.getByRole('button', { name: 'ثبت‌نام' }))

    await waitFor(() => expect(fetchMock).toHaveBeenCalledOnce())
    const [url, init] = fetchMock.mock.calls[0] as unknown as [URL, RequestInit]
    expect(String(url)).toBe(`${window.location.origin}/api/auth/register/`)
    expect(JSON.parse(String(init.body))).toMatchObject({
      first_name: 'Sara',
      username: 'sara_a',
      email: 'sara@example.com',
      phone_country: 'US',
      phone_number: '2025550198',
    })
    expect(await screen.findByText('ثبت‌نام انجام شد. اکنون وارد شوید.')).toBeTruthy()
  })

  it('disables registration submission while the request is pending', async () => {
    let resolveRequest: ((response: Response) => void) | undefined
    const fetchMock = vi.fn(() => new Promise<Response>((resolve) => { resolveRequest = resolve }))
    vi.stubGlobal('fetch', fetchMock)
    renderAt('/register')
    const user = await fillValidRegistration()
    const submit = screen.getByRole('button', { name: 'ثبت‌نام' })
    await user.click(submit)

    await waitFor(() => expect(fetchMock).toHaveBeenCalledOnce())
    expect(screen.getByRole('button', { name: 'در حال ارسال اطلاعات...' }).hasAttribute('disabled')).toBe(true)
    await user.click(screen.getByRole('button', { name: 'در حال ارسال اطلاعات...' }))
    expect(fetchMock).toHaveBeenCalledOnce()

    resolveRequest?.(jsonResponse({ message: 'created', user }, 201))
    expect(await screen.findByText('ثبت‌نام انجام شد. اکنون وارد شوید.')).toBeTruthy()
  })

  it('maps duplicate-email API errors to Persian feedback', async () => {
    const fetchMock = vi.fn(async () =>
      jsonResponse({ email: ['A user with this email already exists.'] }, 400),
    )
    vi.stubGlobal('fetch', fetchMock)
    renderAt('/register')
    const user = await fillValidRegistration()
    await user.click(screen.getByRole('button', { name: 'ثبت‌نام' }))

    expect(await screen.findByText('این ایمیل قبلاً ثبت شده است.')).toBeTruthy()
  })

  it('maps duplicate-username API errors to Persian feedback', async () => {
    const fetchMock = vi.fn(async () =>
      jsonResponse({ username: ['A user with this username already exists.'] }, 400),
    )
    vi.stubGlobal('fetch', fetchMock)
    renderAt('/register')
    const user = await fillValidRegistration()
    await user.click(screen.getByRole('button', { name: 'ثبت‌نام' }))

    expect(await screen.findByText('این نام کاربری قبلاً استفاده شده است.')).toBeTruthy()
  })

  it('logs in with the identifier field and persists the returned session', async () => {
    const fetchMock = vi.fn(async () => jsonResponse(loginResponse))
    vi.stubGlobal('fetch', fetchMock)
    renderAt('/login')
    const user = userEvent.setup()
    await user.type(screen.getByLabelText('نام کاربری یا ایمیل'), 'sara@example.com')
    await user.type(screen.getByLabelText('رمز عبور', { selector: 'input' }), 'StrongPass123!')
    await user.click(screen.getByRole('button', { name: 'ورود' }))

    await screen.findByText('خروج')
    const [, init] = fetchMock.mock.calls[0] as unknown as [URL, RequestInit]
    expect(JSON.parse(String(init.body))).toEqual({
      identifier: 'sara@example.com',
      password: 'StrongPass123!',
    })
    expect(readAuthSession()?.tokens.refresh).toBe('refresh-1')
  })

  it('restores authenticated navigation from session storage after reload', () => {
    sessionStorage.setItem('github-guide.auth.v1', JSON.stringify({
      tokens: { access: 'access-1', refresh: 'refresh-1' },
      user,
    }))
    renderAt('/')

    expect(screen.getByText('Sara Ahmadi')).toBeTruthy()
    expect(screen.getByRole('button', { name: 'خروج' })).toBeTruthy()
  })

  it('clears local credentials and signed-in navigation when logout fails', async () => {
    sessionStorage.setItem('github-guide.auth.v1', JSON.stringify({
      tokens: { access: 'access-1', refresh: 'refresh-1' },
      user,
    }))
    const fetchMock = vi.fn(async () => jsonResponse({ detail: 'temporary error' }, 500))
    vi.stubGlobal('fetch', fetchMock)
    renderAt('/')
    await userEvent.setup().click(screen.getByRole('button', { name: 'خروج' }))

    await screen.findByRole('link', { name: 'ورود' })
    expect(readAuthSession()).toBeNull()
    expect(fetchMock).toHaveBeenCalledOnce()
  })

  it('validates required login fields without making a request', async () => {
    const fetchMock = vi.fn()
    vi.stubGlobal('fetch', fetchMock)
    renderAt('/login')
    await userEvent.setup().click(screen.getByRole('button', { name: 'ورود' }))

    expect(await screen.findByText('نام کاربری یا ایمیل را وارد کنید.')).toBeTruthy()
    expect(screen.getByText('وارد کردن رمز عبور الزامی است.')).toBeTruthy()
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('shows a Persian invalid-credentials message for a rejected login', async () => {
    const fetchMock = vi.fn(async () => jsonResponse({ detail: 'Invalid credentials' }, 401))
    vi.stubGlobal('fetch', fetchMock)
    renderAt('/login')
    const user = userEvent.setup()
    await user.type(screen.getByLabelText('نام کاربری یا ایمیل'), 'sara')
    await user.type(screen.getByLabelText('رمز عبور', { selector: 'input' }), 'bad-password')
    await user.click(screen.getByRole('button', { name: 'ورود' }))

    expect(await screen.findByText('نام کاربری یا رمز عبور اشتباه است.')).toBeTruthy()
    expect(readAuthSession()).toBeNull()
  })

  it('sends logout credentials and clears the signed-in navigation on success', async () => {
    sessionStorage.setItem('github-guide.auth.v1', JSON.stringify({
      tokens: { access: 'access-1', refresh: 'refresh-1' },
      user,
    }))
    const fetchMock = vi.fn(async () => jsonResponse({ message: 'logged out' }))
    vi.stubGlobal('fetch', fetchMock)
    renderAt('/')
    await userEvent.setup().click(screen.getByRole('button', { name: 'خروج' }))

    await screen.findByRole('link', { name: 'ورود' })
    const [, init] = fetchMock.mock.calls[0] as unknown as [URL, RequestInit]
    expect(new Headers(init.headers).get('Authorization')).toBe('Bearer access-1')
    expect(JSON.parse(String(init.body))).toEqual({ refresh: 'refresh-1' })
    expect(readAuthSession()).toBeNull()
  })
})
