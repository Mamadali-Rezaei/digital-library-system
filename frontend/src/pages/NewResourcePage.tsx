import { useRef, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { BookPlus, FileUp, ImagePlus, Library, ScrollText, Trash2 } from 'lucide-react'
import { useAuth } from '../components/useAuth'
import { access, calendars, canCreate, endpoint, validFile } from '../services/catalog'

function Upload({ cover = false, error }: { cover?: boolean; error?: string }) {
  const [file, choose] = useState<File>()
  const input = useRef<HTMLInputElement>(null)
  const label = cover ? 'تصویر جلد' : 'فایل کتاب'
  return <div className="upload-box">
    <label>{cover ? <ImagePlus /> : <FileUp />}{label} {!cover && '*'}
      <small>{cover ? 'JPG · PNG · WEBP' : 'PDF · EPUB'}</small>
      <input ref={input} type="file" name={cover ? 'cover_image' : 'file'} required={!cover}
        accept={cover ? '.png,.jpg,.jpeg,.webp' : '.pdf,.epub'} aria-label={label}
        onChange={event => choose(event.target.files?.[0])} />
    </label>
    {file && <button type="button" aria-label={`حذف ${label}`} onClick={() => {
      if (input.current) input.current.value = ''
      choose(undefined)
    }}><bdi>{file.name} · {(file.size / 1024).toFixed(1)} KB</bdi><Trash2 size={16} /></button>}
    {error && <small className="field-problem">{error}</small>}
  </div>
}

export function NewResourcePage() {
  const { session, authenticatedFetch } = useAuth()
  const [year, setYear] = useState('')
  const [policy, setPolicy] = useState('')
  const [pending, setPending] = useState(false)
  const [message, setMessage] = useState('')
  const [saved, setSaved] = useState(false)
  const [errors, setErrors] = useState<Record<string, string>>({})
  const lock = useRef(false)
  if (!canCreate(session)) return <main className="stacks shelf-state"><p role="alert">مجوز ثبت منبع ندارید.</p><Link to="/catalog">بازگشت به فهرست</Link></main>
  if (saved) return <main className="stacks shelf-state"><Library /><h1 role="status">منبع با موفقیت ثبت شد.</h1><Link to="/catalog">مشاهدهٔ فهرست کتاب‌ها</Link></main>

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (lock.current || !canCreate(session)) return
    const data = new FormData(event.currentTarget)
    lock.current = true
    setPending(true)
    setMessage('')
    setErrors({})
    try {
      for (const [key, value] of Array.from(data.entries())) {
        if (typeof value === 'string' ? !value.trim() : !value.name) data.delete(key)
      }
      const file = data.get('file')
      if (!(file instanceof File) || !await validFile(file)) {
        setErrors({ file: 'فقط PDF یا EPUB معتبر پذیرفته می‌شود.' })
        setMessage('فایل کتاب را بررسی کنید.')
        return
      }
      const response = await authenticatedFetch(endpoint, { method: 'POST', body: data })
      if (response.status === 201) setSaved(true)
      else if (response.status === 409) setMessage('این فایل قبلاً ثبت شده است.')
      else if (response.status === 403) setMessage('مجوز ثبت منبع ندارید.')
      else if (response.status === 400) {
        const details = await response.json().catch(() => ({}))
        const issues: Record<string, string> = {}
        for (const [key, messages] of Object.entries(details)) {
          const first = Array.isArray(messages) ? messages[0] : messages
          issues[key] = typeof first === 'string' && /[آ-ی]/.test(first) ? first : 'مقدار این بخش معتبر نیست.'
        }
        setErrors(issues)
        setMessage('اطلاعات مشخص‌شده را بررسی کنید.')
      } else setMessage('خطای سرور؛ ثبت منبع تأیید نشد.')
    } catch { setMessage('اتصال به کتابخانه برقرار نشد. ثبت منبع را بررسی کنید.') }
    finally { lock.current = false; setPending(false) }
  }

  function field(name: string, label: string, required = false, choices?: Record<string, string>) {
    const props = { name, required, 'aria-invalid': Boolean(errors[name]) }
    const numeric = ['edition_number', 'printing_number', 'publication_year'].includes(name)
    return <label>{label}{required && ' *'}
      {choices ? <select {...props} defaultValue="" onChange={name === 'access_policy' ? e => setPolicy(e.target.value) : undefined}>
        <option value="">انتخاب کنید</option>
        {Object.entries(choices).map(([key, text]) => <option key={key} value={key}>{text}</option>)}
      </select> : name === 'description' ? <textarea {...props} rows={3} /> :
        <input {...props} dir="auto" inputMode={numeric ? 'numeric' : 'text'}
          list={name === 'language' ? 'languages' : undefined}
          onChange={name === 'publication_year' ? e => setYear(e.target.value.trim()) : undefined} />}
      {errors[name] && <small className="field-problem">{errors[name]}</small>}
    </label>
  }
  return <main className="stacks entry">
    <header className="shelf-title"><BookPlus /><h1>ثبت منبع جدید</h1><Link to="/catalog">فهرست کتاب‌ها</Link></header>
    <form onSubmit={submit}>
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
        <Upload error={errors.file} /><Upload cover error={errors.cover_image} />
      </fieldset>
      {message && <p role="alert">{message}</p>}
      <button type="submit" disabled={pending}><BookPlus />{pending ? 'در حال ثبت...' : 'ثبت منبع'}</button>
    </form>
  </main>
}
