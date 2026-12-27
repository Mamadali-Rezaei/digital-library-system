import type { PropsWithChildren } from 'react'
import { BookOpen, Sparkles } from 'lucide-react'
import { NavLink } from 'react-router-dom'
import { AppShell } from './AppShell'

interface AuthCardProps extends PropsWithChildren {
  title: string
  description: string
  notice?: string
}

export function AuthCard({ title, description, notice, children }: AuthCardProps) {
  return (
    <AppShell>
      <section className="auth-card" aria-labelledby="auth-title">
        <div className="auth-card__content">
          <nav className="auth-tabs" aria-label="ورود و ثبت‌نام">
            <NavLink to="/login">ورود</NavLink>
            <NavLink to="/register">ثبت‌نام</NavLink>
          </nav>
          <header className="auth-card__header">
            <h1 id="auth-title">{title}</h1>
            <p>{description}</p>
          </header>
          {notice && <p className="form-notice" role="status">{notice}</p>}
          {children}
        </div>
        <aside className="auth-card__aside" aria-label="کتابخانهٔ دیجیتال">
          <div className="auth-card__aside-brand"><BookOpen size={22} aria-hidden="true" /> کتابخانهٔ دیجیتال</div>
          <div className="auth-book-art" aria-hidden="true">
            <span className="auth-book auth-book--one" />
            <span className="auth-book auth-book--two" />
            <span className="auth-book auth-book--three" />
            <span className="auth-book auth-book--four" />
            <span className="auth-book-art__glow"><Sparkles size={25} /></span>
          </div>
          <p className="auth-card__aside-caption">منابع، اعضا و امانت‌ها؛ روشن و یکپارچه.</p>
        </aside>
      </section>
    </AppShell>
  )
}
