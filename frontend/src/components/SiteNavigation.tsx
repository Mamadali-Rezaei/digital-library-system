import { useState } from 'react'
import { Link, NavLink } from 'react-router-dom'
import { ArrowLeft, BookOpen, LogIn, LogOut, UserRound } from 'lucide-react'
import { useAuth } from './useAuth'
import { Plus, Search } from 'lucide-react'
import { canCreate } from '../services/catalog'

export function SiteNavigation() {
  const { session, logout } = useAuth()
  const [logoutMessage, setLogoutMessage] = useState<string | null>(null)
  const [isLoggingOut, setIsLoggingOut] = useState(false)

  async function handleLogout() {
    setIsLoggingOut(true)
    setLogoutMessage(null)
    try {
      setLogoutMessage(await logout())
    } finally {
      setIsLoggingOut(false)
    }
  }

  const fullName = session
    ? `${session.user.first_name} ${session.user.last_name}`.trim() || session.user.username
    : null

  return (
    <header className="site-header">
      <Link className="site-header__brand" to="/">
        <span className="site-header__brand-mark"><BookOpen size={22} aria-hidden="true" /></span>
        <span className="site-header__brand-copy">
          <strong>کتابخانهٔ دیجیتال</strong>
          <small>سامان‌دهی دانش و منابع</small>
        </span>
      </Link>
      <nav className="site-header__nav" aria-label="ناوبری اصلی">
        <Link className="site-header__home-link" to="/">خانه</Link>
        <NavLink to="/catalog">فهرست کتاب‌ها</NavLink>
        <label className="book-search"><Search size={16} /><input type="search" disabled aria-label="جست‌وجوی کتاب" placeholder="جست‌وجوی کتاب · به‌زودی" /></label>
        {canCreate(session) && <NavLink className="new-book-link" to="/resources/new"><Plus size={17} />ثبت منبع جدید</NavLink>}
        {session ? (
          <div className="site-header__account">
            <span className="site-header__name"><UserRound size={17} aria-hidden="true" />{fullName}</span>
            <button type="button" onClick={handleLogout} disabled={isLoggingOut}>
              <LogOut size={16} aria-hidden="true" />{isLoggingOut ? 'در حال خروج...' : 'خروج'}
            </button>
          </div>
        ) : (
          <>
            <NavLink className="site-header__login-link" to="/login"><LogIn size={16} aria-hidden="true" />ورود</NavLink>
            <NavLink className="site-header__register-link" to="/register">ثبت‌نام <ArrowLeft size={16} aria-hidden="true" /></NavLink>
          </>
        )}
      </nav>
      {logoutMessage && <p className="site-header__message" role="status">{logoutMessage}</p>}
    </header>
  )
}
