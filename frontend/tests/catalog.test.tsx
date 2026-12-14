// @vitest-environment jsdom
import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'
import App from '../src/App'
import { AuthProvider } from '../src/components/AuthProvider'

function open(path = '/catalog') {
  render(<MemoryRouter initialEntries={[path]}><AuthProvider><App /></AuthProvider></MemoryRouter>)
}

afterEach(() => { cleanup(); vi.unstubAllGlobals() })

it('loads the guest catalog and distinguishes an empty page', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json({ count: 0, results: [], previous: null, next: null })))
  open()
  expect(screen.getByText('در حال بارگذاری کتاب‌ها...')).toBeTruthy()
  expect(await screen.findByText('هنوز کتابی ثبت نشده است.')).toBeTruthy()
  expect(screen.queryByText('ثبت منبع جدید')).toBeNull()
})

it('denies guest access to upload controls', () => {
  open('/resources/new')
  expect(screen.getByRole('alert').textContent).toContain('مجوز')
  expect(document.querySelector('input[type=file]')).toBeNull()
})

it('distinguishes network errors from server failures', async () => {
  vi.stubGlobal('fetch', vi.fn().mockRejectedValueOnce(new TypeError()).mockResolvedValueOnce(new Response('', { status: 500 })))
  open()
  expect((await screen.findByRole('alert')).textContent).toContain('اتصال')
  screen.getByText('تلاش دوباره').click()
  expect(await screen.findByText(/خطای سرور/)).toBeTruthy()
})
