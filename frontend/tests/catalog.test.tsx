// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import fallback from '../src/assets/default-cover.jpg'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'
import App from '../src/App'
import { AuthProvider } from '../src/components/AuthProvider'

function open(path = '/catalog') {
  render(<MemoryRouter initialEntries={[path]}><AuthProvider><App /></AuthProvider></MemoryRouter>)
}

afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.unstubAllEnvs() })

it('pages by edition and only requests covers that exist', async () => {
  vi.stubGlobal('scrollTo', vi.fn())
  vi.stubEnv('VITE_API_BASE_URL', 'https://api.example.test')
  const first = '/api/resources/?page=1&page_size=8'
  const second = '/api/resources/?page=2&page_size=8'
  const book = { resource_id: 41, title: 'Clean Code', access_policy: 'PUBLIC', authors: [],
    categories: [], publication_year: null, format: null, has_cover: false }
  const request = vi.fn(async (url: URL) => {
    const path = url.pathname + url.search
    if (path === first) return Response.json({ count: 9, previous: null, next: second,
      results: [{ ...book, edition_id: 57, has_cover: true, resource_description: 'اثر',
        edition_description: 'ویرایش دوم', publishers: ['ناشر الف'], tags: ['برنامه‌نویسی'] },
        { ...book, edition_id: 56 }] })
    if (path === second) return Response.json({ count: 9, previous: '/api/resources/?page_size=8',
      next: null, results: [{ ...book, edition_id: 12, title: 'Last' }] })
    return new Response(null, { status: 404 })
  })
  vi.stubGlobal('fetch', request)
  open()
  expect(await screen.findAllByRole('article')).toHaveLength(2)
  await waitFor(() => expect(request.mock.calls.map(([url]) => url.href)).toEqual([
    `https://api.example.test${first}`, 'https://api.example.test/api/resources/57/cover/',
  ]))
  for (const img of document.querySelectorAll('.book-art img')) expect(img.getAttribute('src')).toBe(fallback)
  for (const text of ['اثر', 'ویرایش دوم', 'ناشر الف', 'برنامه‌نویسی']) expect(document.querySelector('dialog')?.textContent).toContain(text)
  fireEvent.click(screen.getByText('بعدی'))
  expect(await screen.findByRole('heading', { name: 'Last' })).toBeTruthy()
  expect((screen.getByText('بعدی') as HTMLButtonElement).disabled).toBe(true)
  fireEvent.click(screen.getByText('قبلی'))
  expect(await screen.findAllByRole('article')).toHaveLength(2)
})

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

it('keeps server messages when a catalog error has no detail field', async () => {
  const message = 'فهرست موقتاً در دسترس نیست.'
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json({ message, code: 'unavailable' }, { status: 500 })))
  open()
  expect((await screen.findByRole('alert')).textContent).toContain(message)
})

it('distinguishes network errors from server failures', async () => {
  vi.stubGlobal('fetch', vi.fn().mockRejectedValueOnce(new TypeError()).mockResolvedValueOnce(new Response('', { status: 500 })))
  open()
  expect((await screen.findByRole('alert')).textContent).toContain('اتصال')
  screen.getByText('تلاش دوباره').click()
  expect(await screen.findByText(/خطای سرور/)).toBeTruthy()
})
