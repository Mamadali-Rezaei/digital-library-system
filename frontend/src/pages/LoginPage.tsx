import { useState, type ChangeEvent, type FormEvent } from 'react'
import { ArrowLeft, UserRound } from 'lucide-react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { AuthCard } from '../components/AuthCard'
import { PasswordField } from '../components/PasswordField'
import { useAuth } from '../components/useAuth'
import { authErrorMessage, fieldErrorsFromApi } from '../services/auth-errors'
import { validateLogin, type LoginErrors, type LoginInput } from '../services/auth-validation'

export function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const notice = (location.state as { notice?: string } | null)?.notice
  const [values, setValues] = useState<LoginInput>({ identifier: '', password: '' })
  const [errors, setErrors] = useState<LoginErrors>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [passwordVisible, setPasswordVisible] = useState(false)

  function update(field: keyof LoginInput, value: string) {
    setValues((current) => ({ ...current, [field]: value }))
    setErrors((current) => ({ ...current, [field]: undefined }))
    setFormError(null)
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const validationErrors = validateLogin(values)
    setErrors(validationErrors)
    setFormError(null)
    if (Object.keys(validationErrors).length) return

    setIsSubmitting(true)
    try {
      await login(values)
      navigate('/', { replace: true })
    } catch (error) {
      const fieldErrors = fieldErrorsFromApi(error)
      setErrors(fieldErrors)
      if (Object.keys(fieldErrors).length === 0) setFormError(authErrorMessage(error, 'login'))
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <AuthCard title="ورود به حساب" description="با نام کاربری یا ایمیل وارد شوید." notice={notice}>
      <form className="auth-form" noValidate onSubmit={handleSubmit}>
        {formError && <p className="form-error" role="alert">{formError}</p>}
        <div className="form-field">
          <label htmlFor="identifier">نام کاربری یا ایمیل</label>
          <div className="input-with-icon">
            <UserRound size={17} aria-hidden="true" />
            <input
              id="identifier"
              name="identifier"
              type="text"
              value={values.identifier}
              onChange={(event: ChangeEvent<HTMLInputElement>) => update('identifier', event.target.value)}
              autoComplete="username"
              aria-invalid={Boolean(errors.identifier)}
              aria-describedby={errors.identifier ? 'identifier-error' : undefined}
            />
          </div>
          {errors.identifier && <p className="field-error" id="identifier-error">{errors.identifier}</p>}
        </div>
        <PasswordField
          id="password"
          label="رمز عبور"
          value={values.password}
          onChange={(event) => update('password', event.target.value)}
          autoComplete="current-password"
          error={errors.password}
          visible={passwordVisible}
          onToggle={() => setPasswordVisible((visible) => !visible)}
        />
        <button className="primary-button" type="submit" disabled={isSubmitting}>
          {isSubmitting ? 'در حال ارسال اطلاعات...' : <>ورود <ArrowLeft size={17} aria-hidden="true" /></>}
        </button>
      </form>
      <p className="auth-card__footer">
        حساب ندارید؟ <Link to="/register">ثبت‌نام کنید</Link>
      </p>
    </AuthCard>
  )
}
