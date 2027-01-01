// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, expect, it, vi } from 'vitest'
import App from '../src/App'
import { AuthProvider } from '../src/components/AuthProvider'
import { writeAuthSession } from '../src/services/auth-session'
import { fileProblem } from '../src/services/book-validation'

const created = { message: 'منبع ثبت شد.', resource_id: 41, edition_id: 57,
  file_version_id: null, title: '', publication_status: 'DRAFT' }

function open(...responses: Response[]) {
  writeAuthSession({ tokens: { access: 'test-access', refresh: 'test-refresh' },
    user: { id: 8, username: 'sara', first_name: 'Sara', last_name: 'A', email: 's@example.com',
      role: { code: 'LIBRARIAN', name: 'Librarian' } } })
  const posts: RequestInit[] = []
  const request = vi.fn(async (url: URL, init: RequestInit = {}) => {
    if (url.pathname === '/api/authors/') return Response.json([{ id: 12, name: 'Martin' }, { id: 18, name: 'Fowler' }])
    if (url.pathname === '/api/categories/') return Response.json([{ id: 3, name: 'Software', parent_category: null }, { id: 4, name: 'Code', parent_category: 3 }])
    if (url.pathname !== '/api/resources/') throw new Error(url.href)
    if (init.method === 'POST') {
      posts.push(init)
      return responses.shift()!
    }
    return Response.json({ count: 0, results: [], previous: null, next: null })
  })
  vi.stubGlobal('fetch', request)
  render(<MemoryRouter initialEntries={['/resources/new']}><AuthProvider><App /></AuthProvider></MemoryRouter>)
  return { request, posts, user: userEvent.setup() }
}

const control = (name: string) => document.querySelector<HTMLInputElement>(`[name="${name}"]`)!
const submit = () => fireEvent.click(screen.getByRole('button', { name: 'ثبت کتاب' }))

afterEach(() => { cleanup(); sessionStorage.clear(); vi.unstubAllGlobals() })

it('checks the main file extension and size without parsing its contents', () => {
  expect(fileProblem(new File([], 'empty.epub'))).toBeTruthy()
  expect(fileProblem(new File(['text'], 'text.txt'))).toBeTruthy()
  const pdf = new File(['text'], 'book.PDF')
  const limit = 50 * 1024 * 1024
  Object.defineProperty(pdf, 'size', { value: limit, configurable: true })
  expect(fileProblem(pdf)).toBe('')
  Object.defineProperty(pdf, 'size', { value: limit + 1 })
  expect(fileProblem(pdf)).toBeTruthy()
})

it('preserves server detail without a code and omits a stale plan after a policy change', async () => {
  const detail = 'این نسخه تکراری است.'
  const { posts, user } = open(Response.json({ detail }, { status: 409 }), Response.json({ detail: 'دسترسی رد شد.' }, { status: 403 }))
  await user.selectOptions(control('access_policy'), 'SUBSCRIPTION')
  await user.selectOptions(control('required_plan_level'), '2')
  submit()
  expect(await screen.findByText(detail)).toBeTruthy()
  expect((posts[0].body as FormData).get('required_plan_level')).toBe('2')
  await user.selectOptions(control('access_policy'), 'PUBLIC')
  submit()
  expect(await screen.findByText('دسترسی رد شد.')).toBeTruthy()
  expect((posts[1].body as FormData).has('required_plan_level')).toBe(false)
})

it('preserves the draft if a 201 response contains an invalid message', async () => {
  const { user } = open(Response.json({ ...created, message: {} }, { status: 201 }))
  await user.type(control('title'), 'Draft')
  submit()
  expect(await screen.findByRole('alert')).toBeTruthy()
  expect(control('title').value).toBe('Draft')
})

it('creates an empty draft without a file or a legacy id', async () => {
  const { posts } = open(Response.json(created, { status: 201 }))
  submit()
  expect(await screen.findByText(/منبع ثبت شد/)).toBeTruthy()
  const data = posts[0].body as FormData
  expect(data.get('publication_status')).toBe('DRAFT')
  expect(data.has('file')).toBe(false)
  expect(data.has('title')).toBe(false)
})

it('shares lookups and posts repeated IDs, both descriptions and files with bearer auth', async () => {
  const { user, request, posts } = open(Response.json({ ...created, title: 'Book', file_version_id: 63, publication_status: 'PUBLISHED' }, { status: 201 }))
  await screen.findByText('Software')
  expect(screen.getAllByText('Martin')).toHaveLength(2)
  await user.selectOptions(control('publication_status'), 'PUBLISHED')
  for (const name of ['authors', 'translators']) await user.selectOptions(control(name), ['12', '18'])
  await user.selectOptions(control('categories'), ['3', '4'])
  await user.selectOptions(control('access_policy'), 'PUBLIC')
  for (const [name, value] of Object.entries({ title: 'Book', language: 'fa', resource_description: 'اثر', edition_description: 'چاپ دوم' })) {
    fireEvent.change(control(name), { target: { value } })
  }
  const file = new File(['book'], 'book.pdf')
  const cover = new File(['image'], 'cover.jpg')
  await user.upload(control('file'), file)
  await user.upload(control('cover_image'), cover)
  submit()
  expect(await screen.findByText(created.message)).toBeTruthy()
  expect(request.mock.calls.map(([url]) => url.pathname)).toEqual(['/api/authors/', '/api/categories/', '/api/resources/', '/api/resources/'])
  const headers = new Headers(posts[0].headers)
  expect(headers.get('Authorization')).toBe('Bearer test-access')
  expect(headers.has('Content-Type')).toBe(false)
  const data = posts[0].body as FormData
  expect(data.getAll('authors')).toEqual(['12', '18'])
  expect(data.getAll('translators')).toEqual(['12', '18'])
  expect(data.getAll('categories')).toEqual(['3', '4'])
  expect(data.get('resource_description')).toBe('اثر')
  expect(data.get('edition_description')).toBe('چاپ دوم')
  expect(data.get('file')).toBe(file)
  expect(data.get('cover_image')).toBe(cover)
  for (const key of ['tags', 'publishers', 'required_plan_level', 'description', 'keywords']) expect(data.has(key)).toBe(false)
})

it('keeps values and files while showing all field, general and changed conflict messages', async () => {
  const authors = ['برای انتشار، حداقل یک نویسنده الزامی است.', 'نام نویسنده بررسی شود.']
  const detail = 'این فایل قبلاً در سامانه ثبت شده است.'
  const changed = 'نسخه‌ای یکسان پیدا شد.'
  const { user, posts } = open(Response.json({ authors, categories: ['دسته معتبر نیست.'], other: ['خطای دیگر'] }, { status: 400 }),
    ...[detail, changed].map(message => Response.json({ detail: message, code: 'duplicate_file' }, { status: 409 })))
  await user.type(control('title'), 'Draft')
  const file = new File(['book'], 'book.epub')
  await user.upload(control('file'), file)
  submit()
  expect(await screen.findByText('خطای دیگر')).toBeTruthy()
  for (const text of authors) expect(control('authors').parentElement?.textContent).toContain(text)
  expect(control('categories').parentElement?.textContent).toContain('دسته معتبر نیست.')
  for (const text of [detail, changed]) {
    submit()
    expect(await screen.findByText(text)).toBeTruthy()
    expect(control('title').value).toBe('Draft')
    expect(control('file').files?.[0]).toBe(file)
  }
  expect(posts).toHaveLength(3)
})

it('applies publishing requirements only when publishing and validates calendar and plan', async () => {
  const { user, posts } = open()
  await user.selectOptions(control('publication_status'), 'PUBLISHED')
  submit()
  await waitFor(() => expect(control('file').getAttribute('aria-invalid')).toBe('true'))
  for (const key of ['title', 'language', 'authors', 'categories', 'access_policy']) expect(control(key).getAttribute('aria-invalid')).toBe('true')
  await user.selectOptions(control('publication_status'), 'DRAFT')
  await user.selectOptions(control('access_policy'), 'SUBSCRIPTION')
  await user.type(control('publication_year'), '۹۹۹۹')
  submit()
  expect(control('calendar_type').getAttribute('aria-invalid')).toBe('true')
  expect(control('required_plan_level').getAttribute('aria-invalid')).toBe('true')
  await user.selectOptions(control('calendar_type'), 'JALALI')
  submit()
  expect(control('publication_year').getAttribute('aria-invalid')).toBe('true')
  expect(posts).toHaveLength(0)
})
