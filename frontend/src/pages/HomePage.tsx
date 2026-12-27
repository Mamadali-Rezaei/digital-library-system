import {
  ArrowLeft,
  BookOpen,
  BookOpenCheck,
  Files,
  Search,
  ShieldCheck,
  UsersRound,
  Workflow,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { AppShell } from '../components/AppShell'

const features = [
  {
    icon: BookOpenCheck,
    title: 'سامان‌دهی منابع',
    description: 'اطلاعات کتاب‌های چاپی و دیجیتال را با ساختاری منظم کنار هم نگه دارید.',
  },
  {
    icon: Search,
    title: 'جست‌وجوی دقیق',
    description: 'عنوان، نویسنده، موضوع یا شناسهٔ کتاب را برای رسیدن به منبع دلخواه دنبال کنید.',
  },
  {
    icon: UsersRound,
    title: 'مدیریت اعضا',
    description: 'اطلاعات اعضا و سطح دسترسی آن‌ها را در یک مسیر روشن مدیریت کنید.',
  },
  {
    icon: Workflow,
    title: 'گردش امانت',
    description: 'وضعیت امانت و بازگشت منابع را ساده‌تر پیگیری کنید.',
  },
]

export function HomePage() {
  return (
    <AppShell>
      <div className="home-page">
        <section className="home-hero" aria-labelledby="welcome-title">
          <div className="home-hero__copy">
            <p className="home-eyebrow"><BookOpen size={16} aria-hidden="true" /> سامانهٔ مدیریت کتابخانه</p>
            <h1 id="welcome-title">کتابخانهٔ دیجیتال،<br /><span>با نظمِ بیشتر.</span></h1>
            <p className="home-hero__description">
              منابع چاپی و دیجیتال، اعضا، جست‌وجو و گردش امانت را در فضایی یکپارچه سامان دهید؛
              تا هر کتاب، راهی روشن برای پیدا شدن داشته باشد.
            </p>
            <div className="home-hero__actions">
              <Link className="primary-link" to="/register">ساخت حساب <ArrowLeft size={17} aria-hidden="true" /></Link>
              <Link className="secondary-link" to="/login">ورود به سامانه</Link>
            </div>
            <div className="home-hero__assurance">
              <ShieldCheck size={17} aria-hidden="true" />
              <span>دسترسی امن و تجربه‌ای ساده برای کتاب‌داران و اعضا</span>
            </div>
          </div>

          <div className="library-visual" aria-hidden="true">
            <div className="library-visual__halo" />
            <div className="library-visual__glass-card">
              <span className="library-visual__icon"><Files size={19} /></span>
              <span><strong>آرشیوی مرتب</strong><small>از کاغذ تا فایل دیجیتال</small></span>
            </div>
            <div className="library-visual__bookshelf">
              <span className="shelf-book shelf-book--teal" />
              <span className="shelf-book shelf-book--cream" />
              <span className="shelf-book shelf-book--rust" />
              <span className="shelf-book shelf-book--blue" />
              <span className="shelf-book shelf-book--sage" />
              <span className="shelf-book shelf-book--gold" />
              <span className="shelf-book shelf-book--plum" />
              <span className="library-visual__shelf" />
            </div>
            <div className="library-visual__note">
              <BookOpenCheck size={21} />
              <span>هر منبع،<br />سر جای خودش.</span>
            </div>
            <span className="library-visual__spark library-visual__spark--one" />
            <span className="library-visual__spark library-visual__spark--two" />
          </div>
        </section>

        <section className="features-section" id="features" aria-labelledby="features-title">
          <div className="features-section__heading">
            <p className="section-eyebrow">یک کتابخانه، با جریان روشن</p>
            <h2 id="features-title">همه‌چیز برای مدیریت بهتر منابع</h2>
            <p>از ثبت و یافتن منابع تا همراهی اعضا و پیگیری امانت‌ها.</p>
          </div>
          <div className="feature-grid">
            {features.map(({ icon: Icon, title, description }, index) => (
              <article className="feature-card" key={title}>
                <span className={`feature-card__icon feature-card__icon--${index + 1}`}><Icon size={21} aria-hidden="true" /></span>
                <h3>{title}</h3>
                <p>{description}</p>
              </article>
            ))}
          </div>
        </section>

        <section className="home-cta" aria-label="شروع استفاده از سامانه">
          <span className="home-cta__mark"><BookOpen size={23} aria-hidden="true" /></span>
          <div>
            <h2>آماده‌اید کتابخانه‌تان را مرتب‌تر کنید؟</h2>
            <p>حساب کاربری بسازید و وارد فضای مدیریت کتابخانه شوید.</p>
          </div>
          <Link to="/register">شروع کنید <ArrowLeft size={17} aria-hidden="true" /></Link>
        </section>
        <footer className="site-footer">کتابخانهٔ دیجیتال <span>•</span> فضایی برای سامان‌دهی و دسترسی به دانش</footer>
      </div>
    </AppShell>
  )
}
