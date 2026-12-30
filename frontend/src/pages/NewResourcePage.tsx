import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { BookPlus, FileUp, ImagePlus, Library, ScrollText, Trash2 } from 'lucide-react'
import { useAuth } from '../components/useAuth'
import { access, calendars, canCreate } from '../services/catalog'
import { fileProblem, maxima, prepareBook } from '../services/book-validation'
import { bookMessages, createBook, fetchLookups, type Author, type FieldErrors } from '../services/book-api'

function Problems({ name, errors }: { name: string; errors?: string[] }) {
  return errors && <small role="alert" id={`${name}-error`} className="field-problem">
    {errors.map((text, index) => <span key={index}>{text}</span>)}
  </small>
}

function Upload({ cover = false, required = false, error, onProblem }: {
  cover?: boolean; required?: boolean; error?: string[]; onProblem: (name: string, message: string) => void
}) {
  const [file, choose] = useState<File>()
  const input = useRef<HTMLInputElement>(null)
  const label = cover ? 'تصویر جلد' : 'فایل کتاب'
  const name = cover ? 'cover_image' : 'file'
  function select(next?: File) {
    choose(next)
    onProblem(name, next && !cover ? fileProblem(next) : '')
  }
  return <div className="upload-box">
    <label>{cover ? <ImagePlus /> : <FileUp />}{label} {required && '*'}
      <small>{cover ? 'JPG · PNG · WEBP' : 'PDF · EPUB · حداکثر ۵۰ مگابایت'}</small>
      <input ref={input} type="file" name={name} required={required}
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
    <Problems name={name} errors={error} />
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
  const [publish, setPublish] = useState(false)
  const [lookups, setLookups] = useState<Awaited<ReturnType<typeof fetchLookups>>>()
  const [lookupError, setLookupError] = useState('')
  const [policy, setPolicy] = useState('')
  const [pending, setPending] = useState(false)
  const [message, setMessage] = useState('')
  const [errors, setErrors] = useState<FieldErrors>({})

  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    queueMicrotask(() => {
      if (signal.aborted) return
      fetchLookups(signal).then(setLookups).catch(error => {
        if (!signal.aborted) setLookupError(error instanceof TypeError ? bookMessages.network : error.message)
      })
    })
    return () => controller.abort()
  }, [])

  function updateProblem(name: string, problem: string) {
    setErrors(current => {
      const next = { ...current }
      if (problem) next[name] = [problem]
      else delete next[name]
      return next
    })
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
    try {
      const result = Object.keys(issues).length
        ? { message: bookMessages.invalid, fields: issues }
        : await createBook(authenticatedFetch, data, form.elements)
      if (!form.isConnected) return
      if ('edition_id' in result) {
        const notice = result.publication_status === 'PUBLISHED' ? result.message
          : `${result.message} فقط کتاب‌های منتشرشده در فهرست نمایش داده می‌شوند.`
        navigate('/catalog', { replace: true, state: { notice } })
        return
      }
      setErrors(result.fields)
      setMessage(result.message)
      requestAnimationFrame(() => form.querySelector<HTMLElement>('[aria-invalid=true]')?.focus())
    } finally {
      submitting.current = false
      setPending(false)
    }
  }

  function field(name: string, label: string, required = false, choices?: Record<string, string>, initial = '') {
    const props = { name, required, 'aria-invalid': Boolean(errors[name]),
      'aria-describedby': errors[name] ? `${name}-error` : undefined }
    const numeric = Boolean(maxima[name])
    return <label>{label}{required && ' *'}
      {choices ? <select {...props} defaultValue={initial}>
        {!initial && <option value="">انتخاب کنید</option>}
        {Object.entries(choices).map(([key, text]) => <option key={key} value={key}>{text}</option>)}
      </select> : name.endsWith('_description') ? <textarea {...props} placeholder={label} rows={3} /> :
        <input {...props} dir="auto" inputMode={numeric ? 'numeric' : 'text'} disabled={name === 'publishers' || name === 'tags'}
          placeholder={name === 'language' ? 'مثلاً fa یا en' : label}
          list={name === 'language' ? 'languages' : undefined} />}
      <Problems name={name} errors={errors[name]} />
    </label>
  }
  function relation(name: string, label: string, options?: Author[], required = false) {
    return <label>{label}{required && ' *'}
      <select multiple name={name} required={required} disabled={!options?.length}
        aria-invalid={Boolean(errors[name])} aria-describedby={errors[name] ? `${name}-error` : undefined}>
        {options?.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
      </select>
      <Problems name={name} errors={errors[name]} />
    </label>
  }
  return <main className="stacks entry">
    <header className="shelf-title"><BookPlus /><h1>ثبت منبع جدید</h1><Link to="/catalog">فهرست کتاب‌ها</Link></header>
    <form noValidate onSubmit={submit} onChange={event => {
      const target = event.target
      if (!(target instanceof HTMLInputElement || target instanceof HTMLSelectElement || target instanceof HTMLTextAreaElement)) return
      if (target.type !== 'file') updateProblem(target.name, '')
      if (target.name === 'publication_year') updateProblem('calendar_type', '')
      if (target.name === 'calendar_type') updateProblem('publication_year', '')
      if (target.name === 'publication_status') {
        setPublish(target.value === 'PUBLISHED')
        setErrors({})
      }
      if (target.name === 'access_policy') {
        setPolicy(target.value)
        updateProblem('required_plan_level', '')
      }
    }}>
      <p>موارد ستاره‌دار (*) الزامی و سایر موارد اختیاری هستند.</p>
      {lookupError && <p role="alert">{lookupError}</p>}
      <fieldset disabled={pending}>
        <h2><Library /> شناسنامهٔ کتاب</h2>
        {field('title', 'عنوان کتاب', publish)}
        {field('resource_type', 'نوع اثر', false, { BOOK: 'کتاب', ARTICLE: 'مقاله', THESIS: 'پایان‌نامه', JOURNAL: 'نشریه', OTHER: 'سایر' }, 'BOOK')}
        {relation('authors', 'نویسندگان', lookups?.authors, publish)}
        {relation('categories', 'دسته‌بندی‌ها', lookups?.categories, publish)}
        {field('language', 'زبان (کد زبان)', publish)}
        <datalist id="languages"><option value="fa">فارسی</option><option value="en">انگلیسی</option></datalist>
        {field('access_policy', 'سطح دسترسی', publish, access)}
        {field('publication_status', 'وضعیت انتشار', true, { DRAFT: 'پیش‌نویس', PUBLISHED: 'منتشرشده' }, 'DRAFT')}
        {policy === 'SUBSCRIPTION' && field('required_plan_level', 'حداقل سطح اشتراک', true, { 1: 'سطح ۱', 2: 'سطح ۲' })}
        <h2><ScrollText /> مشخصات تکمیلی</h2>
        {relation('translators', 'مترجمان', lookups?.authors)}{field('isbn', 'شابک')}
        {field('publication_year', 'سال انتشار')}{field('calendar_type', 'نوع تقویم', false, calendars)}
        {field('edition_number', 'شماره ویرایش')}{field('printing_number', 'شماره چاپ')}
        {field('publishers', 'ناشران (فعلاً غیرفعال)')}{field('tags', 'برچسب‌ها (فعلاً غیرفعال)')}
        {field('resource_description', 'توضیحات اثر')}{field('edition_description', 'توضیحات ویرایش')}
        <h2><FileUp /> فایل‌ها</h2>
        <Upload required={publish} error={errors.file} onProblem={updateProblem} />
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
