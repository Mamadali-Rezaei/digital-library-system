import { bookMessages, type FieldErrors } from './book-api'

const limits: Record<string, number> = { title: 255, language: 50, isbn: 20 }
export const maxima: Record<string, number> = {
  publication_year: 32767, edition_number: 2147483647, printing_number: 2147483647,
}

type SubmittedRelations = Record<'authors' | 'categories' | 'translators', number[]>

function digits(value: string) {
  return value.replace(/[۰-۹٠-٩]/g, digit => String(digit.charCodeAt(0) % 16))
}

export function fileProblem(file: File) {
  if (!/\.(pdf|epub)$/i.test(file.name)) return bookMessages.format
  if (!file.size) return 'فایل خالی قابل ثبت نیست.'
  if (file.size > 50 * 1024 * 1024) return 'حداکثر حجم فایل ۵۰ مگابایت است.'
  return ''
}

export function prepareBook(form: HTMLFormElement) {
  const raw = new FormData(form)
  const data = new FormData()
  const errors: FieldErrors = {}
  const relations: SubmittedRelations = {
    authors: raw.getAll('authors').map(Number),
    categories: raw.getAll('categories').map(Number),
    translators: raw.getAll('translators').map(Number),
  }
  for (const [name, ids] of Object.entries(relations)) {
    ids.forEach(id => data.append(name, String(id)))
  }
  for (const name of ['title', 'resource_description', 'resource_type', 'edition_description',
    'edition_number', 'printing_number', 'language', 'publication_year', 'calendar_type', 'isbn',
    'access_policy', 'publication_status']) {
    const value = String(raw.get(name) ?? '').trim()
    if (!value) continue
    const max = maxima[name]
    const text = max ? digits(value) : value
    data.append(name, text)
    if (max && (!/^\d+$/.test(text) || Number(text) < 1 || Number(text) > max)) {
      errors[name] = [`عدد صحیح بین ۱ و ${max.toLocaleString('fa')} وارد کنید.`]
    } else if (limits[name] && Array.from(text).length > limits[name]) {
      errors[name] = [`حداکثر ${limits[name].toLocaleString('fa')} نویسه مجاز است.`]
    }
  }
  for (const name of ['file', 'cover_image']) {
    const input = form.elements.namedItem(name)
    const file = input instanceof HTMLInputElement && input.files?.[0]
    if (!file) continue
    data.append(name, file)
    const problem = name === 'file' && fileProblem(file)
    if (problem) errors.file = [problem]
  }
  if (data.get('publication_status') === 'PUBLISHED') {
    for (const key of ['title', 'authors', 'categories', 'language', 'access_policy', 'file']) {
      if (!data.has(key)) errors[key] = ['برای انتشار، تکمیل این بخش الزامی است.']
    }
  } else if (data.get('publication_status') !== 'DRAFT') {
    errors.publication_status = ['وضعیت انتشار معتبر نیست.']
  }
  if (data.get('access_policy') === 'SUBSCRIPTION') {
    const level = raw.get('required_plan_level')
    if (level === '1' || level === '2') data.append('required_plan_level', level)
    else errors.required_plan_level = ['سطح اشتراک ۱ یا ۲ را انتخاب کنید.']
  }
  const year = data.get('publication_year')
  const calendar = data.get('calendar_type')
  if (year && !calendar) errors.calendar_type = ['نوع تقویم را انتخاب کنید.']
  if (calendar && !year) errors.publication_year = ['سال انتشار را وارد کنید.']
  if (year && calendar && !errors.publication_year) {
    const current = new Intl.DateTimeFormat('en', { year: 'numeric', timeZone: 'Asia/Tehran',
      calendar: calendar === 'JALALI' ? 'persian' : 'gregory' }).formatToParts().find(part => part.type === 'year')
    if (Number(year) > Number(current?.value)) errors.publication_year = ['سال انتشار نمی‌تواند در آینده باشد.']
  }
  return { data, errors }
}
