import assert from 'node:assert/strict'
import test from 'node:test'
import { createAuthApi, AuthApiError } from '../src/services/auth-api.ts'

const registration = {
  first_name: 'Sara',
  last_name: 'Ahmadi',
  username: 'sara_ahmadi',
  email: 'sara@example.com',
  phone_country: '',
  phone_number: '',
  password: 'StrongPass123!',
  password_confirm: 'StrongPass123!',
}

const tokens = { access: 'access-old', refresh: 'refresh-old' }
const user = {
  id: 1,
  first_name: 'Sara',
  last_name: 'Ahmadi',
  username: 'sara_ahmadi',
  email: 'sara@example.com',
  role: { name: 'Normal User', code: 'NORMAL_USER' },
}

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

test('register posts the documented fields and omits the optional phone when blank', async () => {
  let requestUrl = ''
  let requestInit: RequestInit = {}
  const api = createAuthApi('https://api.example.test/', async (input, init) => {
    requestUrl = String(input)
    requestInit = init ?? {}
    return jsonResponse({ message: 'ok', user })
  })

  await api.register(registration)

  assert.equal(requestUrl, 'https://api.example.test/api/auth/register/')
  assert.equal(requestInit.method, 'POST')
  assert.deepEqual(JSON.parse(String(requestInit.body)), {
    first_name: 'Sara',
    last_name: 'Ahmadi',
    username: 'sara_ahmadi',
    email: 'sara@example.com',
    password: 'StrongPass123!',
    password_confirm: 'StrongPass123!',
  })
})

test('register sends phone country and number together when supplied', async () => {
  let body: Record<string, unknown> = {}
  const api = createAuthApi('https://api.example.test', async (_input, init) => {
    body = JSON.parse(String(init?.body)) as Record<string, unknown>
    return jsonResponse({ message: 'ok', user })
  })

  await api.register({ ...registration, phone_country: 'ir', phone_number: '9123456789' })

  assert.equal(body.phone_country, 'IR')
  assert.equal(body.phone_number, '9123456789')
})

test('login sends the username-or-email as identifier', async () => {
  let body: Record<string, unknown> = {}
  const api = createAuthApi('https://api.example.test', async (_input, init) => {
    body = JSON.parse(String(init?.body)) as Record<string, unknown>
    return jsonResponse({ message: 'ok', tokens, user })
  })

  const result = await api.login({ identifier: 'sara@example.com', password: 'secret' })

  assert.deepEqual(body, { identifier: 'sara@example.com', password: 'secret' })
  assert.equal(result.tokens.access, 'access-old')
})

test('login accepts a username identifier and normalizes its case', async () => {
  let body: Record<string, unknown> = {}
  const api = createAuthApi('https://api.example.test', async (_input, init) => {
    body = JSON.parse(String(init?.body)) as Record<string, unknown>
    return jsonResponse({ message: 'ok', tokens, user })
  })

  await api.login({ identifier: ' Sara_Ahmadi ', password: 'secret' })

  assert.deepEqual(body, { identifier: 'sara_ahmadi', password: 'secret' })
})

test('logout sends the bearer access token and refresh token body', async () => {
  let requestInit: RequestInit = {}
  const api = createAuthApi('https://api.example.test', async (_input, init) => {
    requestInit = init ?? {}
    return jsonResponse({ message: 'ok' })
  })

  await api.logout(tokens)

  assert.equal(requestInit.method, 'POST')
  assert.equal(new Headers(requestInit.headers).get('Authorization'), 'Bearer access-old')
  assert.deepEqual(JSON.parse(String(requestInit.body)), { refresh: 'refresh-old' })
})

test('concurrent refreshes share one request and return the rotated token pair', async () => {
  let calls = 0
  const api = createAuthApi('https://api.example.test', async (_input, init) => {
    calls += 1
    assert.deepEqual(JSON.parse(String(init?.body)), { refresh: 'refresh-old' })
    await new Promise((resolve) => setTimeout(resolve, 5))
    return jsonResponse({ access: 'access-new', refresh: 'refresh-new' })
  })

  const [first, second] = await Promise.all([
    api.refreshTokens('refresh-old'),
    api.refreshTokens('refresh-old'),
  ])

  assert.equal(calls, 1)
  assert.deepEqual(first, { access: 'access-new', refresh: 'refresh-new' })
  assert.deepEqual(second, first)
})

test('API errors preserve status and structured validation payloads', async () => {
  const api = createAuthApi('https://api.example.test', async () =>
    jsonResponse({ email: ['A user with this email already exists.'] }, 400),
  )

  await assert.rejects(api.register(registration), (error: unknown) => {
    assert.ok(error instanceof AuthApiError)
    assert.equal(error.status, 400)
    assert.deepEqual(error.payload, {
      email: ['A user with this email already exists.'],
    })
    return true
  })
})

test('authorized requests refresh once after 401, rotate tokens, and retry with new access', async () => {
  const calls: Array<{ url: string; authorization: string | null }> = []
  const fetcher = async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input)
    const authorization = new Headers(init?.headers).get('Authorization')
    calls.push({ url, authorization })
    if (url.endsWith('/api/private/')) {
      return authorization === 'Bearer access-new'
        ? jsonResponse({ ok: true })
        : jsonResponse({ detail: 'expired' }, 401)
    }
    return jsonResponse({ access: 'access-new', refresh: 'refresh-new' })
  }
  const api = createAuthApi('https://api.example.test', fetcher)
  let updatedRefreshToken: string | null = null
  let expired = false

  const response = await api.authorizedFetch(
    '/api/private/',
    { method: 'GET' },
    { tokens, user },
    (next) => { updatedRefreshToken = next.tokens.refresh },
    () => { expired = true },
  )

  assert.equal(response.status, 200)
  assert.deepEqual(calls.map((call) => call.authorization), [
    'Bearer access-old',
    null,
    'Bearer access-new',
  ])
  assert.equal(updatedRefreshToken, 'refresh-new')
  assert.equal(expired, false)
})

test('invalid refresh clears the session through the expiration callback', async () => {
  const api = createAuthApi('https://api.example.test', async () =>
    jsonResponse({ detail: 'Token is blacklisted', code: 'token_not_valid' }, 401),
  )
  let expired = false

  await assert.rejects(
    api.authorizedFetch(
      '/api/private/',
      { method: 'GET' },
      { tokens, user },
      () => assert.fail('session must not be updated'),
      () => { expired = true },
    ),
  )
  assert.equal(expired, true)
})