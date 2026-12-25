import { useRef, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { BookPlus, FileUp, ImagePlus, Library, ScrollText, Trash2 } from 'lucide-react'
import { useAuth } from '../components/useAuth'
import { access, calendars, canCreate } from '../services/catalog'
import { fileProblem, maxima, prepareBook } from '../services/book-validation'
import { bookMessages, createBook } from '../services/book-api'

function Upload({ cover = false, error, onProblem }: {
  cover?: boolean; error?: string; onProblem: (name: string, message: string) => void
}) {
  const [file, choose] = useState<File>()
  const input = useRef<HTMLInputElement>(null)
  const label = cover ? 'تصویر جلد' : 'فایل کتاب'
  const name = cover ? 'cover_image' : 'file'
  async function select(next?: File) {
    choose(next)
    onProblem(name, '')
    if (!next) return
    const problem = await fileProblem(next, cover)
    if (problem && input.current?.files?.[0] === next) onProblem(name, problem)
  }
  return <div className="upload-box">
    <label>{cover ? <ImagePlus /> : <FileUp />}{label} {!cover && '*'}
      <small>{cover ? 'JPG · PNG · WEBP' : 'PDF · EPUB'}</small>
      <input ref={input} type="file" name={name} required={!cover}
        aria-invalid={Boolean(error)} aria-describedby={error ? `${name}-error` : undefined}
        accept={cover ? '.png,.jpg,.jpeg,.webp' : '.pdf,.epub'} aria-label={label}
        onChange={event => void select(event.target.files?.[0])} />
    </label>
    {file && <><p dir="auto">{file.name} · <bdi>{file.size.toLocaleString('fa')} بایت</bdi></p>
    <button type="button" aria-label={`حذف ${label}`} onClick={() => {
      if (input.current) input.current.value = ''
      void select()
      input.current?.focus()
    }}><Trash2 size={16} /> حذف فایل</button></>}
    {error && <small role="alert" id={`${name}-error`} className="field-problem">{error}</small>}
  </div>
}

export function NewResourcePage() {
  const { session } = useAuth()
  const [startedSignedIn] = useState(Boolean(session))
  if (!canCreate(session)) return <main className="stacks shelf-state">
    <p role="alert">{!session && startedSignedIn ? bookMessages.expired : session ? bookMessages.denied : 'مجوز ثبت منبع ندارید.'}</p>
    {!session && <p><Link to="/login">ورود به حساب</Link></p>}
    <Link to="/catalog">بازگشت به فهرست</Link>
  </main>
  return <BookForm key={session?.user.id} />
}

function BookForm() {
  const { session, authenticatedFetch } = useAuth()
  const navigate = useNavigate()
  const submitting = useRef(false)
  const [year, setYear] = useState('')
  const [policy, setPolicy] = useState('')
  const [pending, setPending] = useState(false)
  const [message, setMessage] = useState('')
  const [errors, setErrors] = useState<Record<string, string>>({})

  function updateProblem(name: string, problem: string) {
    setErrors(current => ({ ...current, [name]: problem }))
    setMessage('')
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (submitting.current || !canCreate(session)) return
    const form = event.currentTarget
    const { data, errors: issues } = prepareBook(form)
    submitting.current = true
    setPending(true)
    setMessage('')
    setErrors({})
    try {
      for (const name of ['file', 'cover_image']) {
        const file = data.get(name)
        if (!(file instanceof File)) continue
        const problem = await fileProblem(file, name === 'cover_image')
        if (problem) issues[name] = problem
      }
      if (!form.isConnected) return
      const failure = Object.keys(issues).length
        ? { message: bookMessages.invalid, fields: issues }
        : await createBook(authenticatedFetch, data)
      if (!form.isConnected) return
      if (!failure) {
        const published = data.get('publication_status') === 'PUBLISHED'
        form.reset()
        navigate('/catalog', { replace: true, state: { notice: published
          ? 'کتاب با موفقیت ثبت شد.'
          : 'کتاب با موفقیت ثبت شد. فقط کتاب‌های منتشرشده در فهرست نمایش داده می‌شوند.' } })
        return
      }
      setErrors(failure.fields)
      setMessage(failure.message)
      requestAnimationFrame(() => form.querySelector<HTMLElement>('[aria-invalid=true]')?.focus())
    } finally {
      submitting.current = false
      setPending(false)
    }
  }

  function field(name: string, label: string, required = false, choices?: Record<string, string>) {
    const props = { name, required, 'aria-invalid': Boolean(errors[name]),
      'aria-describedby': errors[name] ? `${name}-error` : undefined }
    const numeric = Boolean(maxima[name])
    return <label>{label}{required && ' *'}
      {choices ? <select {...props} defaultValue="" onChange={name === 'access_policy' ? e => setPolicy(e.target.value) : undefined}>
        <option value="">انتخاب کنید</option>
        {Object.entries(choices).map(([key, text]) => <option key={key} value={key}>{text}</option>)}
      </select> : name === 'description' ? <textarea {...props} placeholder="معرفی کوتاه کتاب" rows={3} /> :
        <input {...props} dir="auto" inputMode={numeric ? 'numeric' : 'text'}
          placeholder={name === 'language' ? 'مثلاً fa یا en' : name === 'keywords' ? 'تاریخ، ادبیات' : label}
          list={name === 'language' ? 'languages' : undefined}
          onChange={name === 'publication_year' ? e => setYear(e.target.value.trim()) : undefined} />}
      {errors[name] && <small id={`${name}-error`} className="field-problem">{errors[name]}</small>}
    </label>
  }
  return <main className="stacks entry">
    <header className="shelf-title"><BookPlus /><h1>ثبت منبع جدید</h1><Link to="/catalog">فهرست کتاب‌ها</Link></header>
    <form noValidate onSubmit={submit} onChange={event => {
      const target = event.target
      if (!(target instanceof HTMLInputElement || target instanceof HTMLSelectElement || target instanceof HTMLTextAreaElement)) return
      if (target.type !== 'file') updateProblem(target.name, '')
      if (target.name === 'publication_year') updateProblem('calendar_type', '')
      if (target.name === 'access_policy') updateProblem('required_plan_level', '')
    }}>
      <p>موارد ستاره‌دار (*) الزامی و سایر موارد اختیاری هستند.</p>
      <fieldset disabled={pending}>
        <h2><Library /> شناسنامهٔ کتاب</h2>
        {field('title', 'عنوان کتاب', true)}{field('author', 'نویسنده', true)}
        {field('category', 'دسته‌بندی', true)}{field('language', 'زبان (کد زبان)', true)}
        <datalist id="languages"><option value="fa">فارسی</option><option value="en">انگلیسی</option></datalist>
        {field('access_policy', 'سطح دسترسی', true, access)}
        {field('publication_status', 'وضعیت انتشار', true, { DRAFT: 'پیش‌نویس', PUBLISHED: 'منتشرشده', ARCHIVED: 'بایگانی' })}
        {policy === 'SUBSCRIPTION' && field('required_plan_level', 'حداقل سطح اشتراک', true, { 1: 'سطح ۱', 2: 'سطح ۲' })}
        <h2><ScrollText /> مشخصات تکمیلی</h2>
        {field('publisher', 'ناشر')}{field('isbn', 'شابک')}
        {field('publication_year', 'سال انتشار')}{year && field('calendar_type', 'نوع تقویم', true, calendars)}
        {field('edition_number', 'شماره ویرایش')}{field('printing_number', 'شماره چاپ')}
        {field('keywords', 'کلیدواژه‌ها (با ویرگول جدا کنید)')}{field('description', 'توضیحات')}
        <h2><FileUp /> فایل‌ها</h2>
        <Upload error={errors.file} onProblem={updateProblem} />
        <Upload cover error={errors.cover_image} onProblem={updateProblem} />
      </fieldset>
      {message && <p className="form-error" role="alert">{message}</p>}
      <div className="entry-actions">
        <button type="submit" disabled={pending}><BookPlus />{pending ? 'در حال ثبت کتاب…' : 'ثبت کتاب'}</button>
        {pending ? <span role="status">لطفاً صبر کنید.</span> : <Link to="/catalog">انصراف</Link>}
      </div>
    </form>
  </main>
}
