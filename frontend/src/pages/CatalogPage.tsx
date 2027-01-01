import { useEffect, useRef, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { BookOpen, ChevronLeft, ChevronRight, Library, X } from 'lucide-react'
import { useAuth } from '../components/useAuth'
import fallback from '../assets/default-cover.jpg'
import { access, calendars, CatalogError, endpoint, fetchShelf, guestFetch, type Book, type Shelf } from '../services/catalog'

function useRequest() {
  const { session, authenticatedFetch } = useAuth()
  return session ? authenticatedFetch : guestFetch
}

function Cover({ book }: { book: Book }) {
  const request = useRequest()
  const [src, setSrc] = useState(fallback)
  useEffect(() => {
    if (book.has_cover !== true) return
    const controller = new AbortController()
    let url: string | undefined
    Promise.resolve().then(() => {
      controller.signal.throwIfAborted()
      return request(`${endpoint}${book.edition_id}/cover/`, { signal: controller.signal })
    })
      .then(async response => {
        if (!response.ok) return
        const blob = await response.blob()
        if (!controller.signal.aborted) {
          url = URL.createObjectURL(blob)
          setSrc(url)
        }
      }).catch(() => { /* Keep the library cover when the image is unavailable. */ })
    return () => { controller.abort(); if (url) URL.revokeObjectURL(url) }
  }, [book, request])
  return <img src={src} alt="" onError={() => setSrc(fallback)} />
}

function BookCard({ book }: { book: Book }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const year = book.publication_year && book.calendar_type
    ? `${book.publication_year.toLocaleString('fa', { useGrouping: false })} ${calendars[book.calendar_type]}` : ''
  return <article className="book-card">
    <div className="book-art"><Cover book={book} />{book.format && <b>{book.format}</b>}</div>
    <div className="book-info">
      <span className={`policy ${book.access_policy}`}>{access[book.access_policy]}</span>
      <h2 dir="auto">{book.title}</h2>
      <span>{book.authors.join('، ')}</span>
      <small>{[book.categories.join('، '), year].filter(Boolean).join(' · ')}</small>
      <button onClick={() => dialog.current?.showModal()}>مشاهده جزئیات <ChevronLeft size={17} /></button>
    </div>
    <dialog ref={dialog} aria-label={book.title}>
      <button onClick={() => dialog.current?.close()} aria-label="بستن"><X /></button>
      <h2>{book.title}</h2><p>{book.authors.join('، ')}</p>
      <p>{[book.categories.join('، '), year, book.language, book.format, access[book.access_policy]].filter(Boolean).join(' · ')}</p>
      {book.resource_description && <p>{book.resource_description}</p>}
      {book.edition_description && <p>توضیحات ویرایش: {book.edition_description}</p>}
      {book.translators.length > 0 && <p>مترجم: {book.translators.join('، ')}</p>}
      {book.publishers.length > 0 && <p>ناشر: {book.publishers.join('، ')}</p>}
      {book.isbn && <p>شابک: <bdi>{book.isbn}</bdi></p>}
      {book.edition_number && <p>ویرایش: {book.edition_number}</p>}
      {book.printing_number && <p>چاپ: {book.printing_number}</p>}
      {book.tags.length > 0 && <p>برچسب‌ها: {book.tags.join('، ')}</p>}
    </dialog>
  </article>
}

export function CatalogPage() {
  const { session } = useAuth()
  const [startedSignedIn] = useState(Boolean(session))
  return <Catalog key={`${session?.user.id}:${session?.user.role.code}`} signedOut={startedSignedIn && !session} />
}

function Catalog({ signedOut }: { signedOut: boolean }) {
  const request = useRequest()
  const notice = (useLocation().state as { notice?: string } | null)?.notice
  const [page, setPage] = useState(1)
  const [attempt, retry] = useState(0)
  const [shelf, setShelf] = useState<Shelf>()
  const [error, setError] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    async function load() {
      try {
        const data = await fetchShelf(request, page, signal)
        if (!signal.aborted) setShelf(data)
      } catch (cause) {
        if (!signal.aborted) setError(cause instanceof CatalogError
          ? cause.message : 'اتصال به کتابخانه برقرار نشد.')
      }
    }
    queueMicrotask(() => { if (!signal.aborted) void load() })
    return () => controller.abort()
  }, [page, attempt, request])

  function move(target: number | null) {
    if (!target) return
    setShelf(undefined)
    setPage(target)
    window.scrollTo(0, 0)
  }
  return <main className="stacks">
    <header className="shelf-title"><Library /><h1>فهرست کتاب‌ها</h1>
      {shelf && <span>{shelf.count.toLocaleString('fa')} کتاب</span>}
    </header>
    {notice && <p className="form-notice" role="status">{notice}</p>}
    {signedOut && <p role="status">برای مشاهده کتاب‌های غیرعمومی دوباره وارد شوید.</p>}
    {error ? <div className="shelf-state" role="alert"><p>{error}</p><button onClick={() => { setError(''); retry(attempt + 1) }}>تلاش دوباره</button></div>
      : !shelf ? <p className="shelf-state" role="status">در حال بارگذاری کتاب‌ها...</p>
      : !shelf.results.length ? <div className="shelf-state" role="status"><BookOpen size={44} /><p>هنوز کتابی ثبت نشده است.</p></div>
      : <section className="book-grid">{shelf.results.map(book => <BookCard key={book.edition_id} book={book} />)}</section>}
    {shelf && shelf.totalPages > 1 && <nav className="pages" aria-label="صفحه‌بندی">
      <button disabled={!shelf.previous} onClick={() => move(shelf.previous)}><ChevronRight />قبلی</button>
      صفحهٔ {page.toLocaleString('fa')} از {shelf.totalPages.toLocaleString('fa')}
      <button disabled={!shelf.next} onClick={() => move(shelf.next)}>بعدی<ChevronLeft /></button>
    </nav>}
  </main>
}
