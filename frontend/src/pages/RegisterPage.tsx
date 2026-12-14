import { useState, type ChangeEvent, type FormEvent } from 'react'
import { AtSign, Mail, UserPlus, UserRound } from 'lucide-react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { AuthCard } from '../components/AuthCard'
import { CountryPhoneField } from '../components/CountryPhoneField'
import { PasswordField } from '../components/PasswordField'
import { useAuth } from '../components/useAuth'
import { authErrorMessage, fieldErrorsFromApi } from '../services/auth-errors'
import {
  normalizeRegistrationInput,
  validateRegistration,
  type RegistrationErrors,
  type RegistrationInput,
} from '../services/auth-validation'

const emptyValues: RegistrationInput = {
  first_name: '',
  last_name: '',
  username: '',
  email: '',
  phone_country: 'IR',
  phone_number: '',
  password: '',
  password_confirm: '',
}

export function RegisterPage() {
  const { register } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [values, setValues] = useState(emptyValues)
  const [errors, setErrors] = useState<RegistrationErrors>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [passwordVisible, setPasswordVisible] = useState(false)
  const [confirmationVisible, setConfirmationVisible] = useState(false)
  const notice = (location.state as { notice?: string } | null)?.notice

  function update(field: keyof RegistrationInput, value: string) {
    setValues((current) => ({ ...current, [field]: value }))
    setErrors((current) => ({ ...current, [field]: undefined }))
    setFormError(null)
  }

  function textField(
    field: 'first_name' | 'last_name' | 'username' | 'email',
    label: string,
    autoComplete: string,
    type = 'text',
    hint?: string,
  ) {
    const errorId = `${field}-error`
    const FieldIcon = field === 'email' ? Mail : field === 'username' ? AtSign : UserRound
    return (
      <div className="form-field">
        <label htmlFor={field}>{label}</label>
        <div className="input-with-icon">
          <FieldIcon size={17} aria-hidden="true" />
          <input
            id={field}
            name={field}
            type={type}
            value={values[field]}
            onChange={(event: ChangeEvent<HTMLInputElement>) => update(field, event.target.value)}
            autoComplete={autoComplete}
            aria-invalid={Boolean(errors[field])}
            aria-describedby={errors[field] ? errorId : undefined}
          />
        </div>
        {hint && <p className="field-hint">{hint}</p>}
        {errors[field] && <p className="field-error" id={errorId}>{errors[field]}</p>}
      </div>
    )
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const normalized = normalizeRegistrationInput(values)
    const validationErrors = validateRegistration(normalized)
    setErrors(validationErrors)
    setFormError(null)
    if (Object.keys(validationErrors).length) return

    setIsSubmitting(true)
    try {
      await register(normalized)
      navigate('/login', {
        replace: true,
        state: { notice: 'ثبت‌نام انجام شد. اکنون وارد شوید.' },
      })
    } catch (error) {
      const fieldErrors = fieldErrorsFromApi(error)
      setErrors(fieldErrors)
      if (Object.keys(fieldErrors).length === 0) setFormError(authErrorMessage(error, 'register'))
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <AuthCard
      title="ایجاد حساب کاربری"
      description="اطلاعات خود را برای ثبت‌نام وارد کنید."
      notice={notice}
    >
      <form className="auth-form" noValidate onSubmit={handleSubmit}>
        {formError && <p className="form-error" role="alert">{formError}</p>}
        {textField('first_name', 'نام', 'given-name')}
        {textField('last_name', 'نام خانوادگی', 'family-name')}
        {textField('username', 'نام کاربری', 'username')}
        {textField('email', 'ایمیل', 'email', 'email')}
        <CountryPhoneField
          country={values.phone_country}
          number={values.phone_number}
          countryError={errors.phone_country}
          numberError={errors.phone_number}
          onCountryChange={(value) => update('phone_country', value)}
          onNumberChange={(value) => update('phone_number', value)}
        />
        <PasswordField
          id="password"
          label="رمز عبور"
          value={values.password}
          onChange={(event) => update('password', event.target.value)}
          autoComplete="new-password"
          error={errors.password}
          visible={passwordVisible}
          onToggle={() => setPasswordVisible((visible) => !visible)}
        />
        <PasswordField
          id="password_confirm"
          label="تکرار رمز عبور"
          value={values.password_confirm}
          onChange={(event) => update('password_confirm', event.target.value)}
          autoComplete="new-password"
          error={errors.password_confirm}
          visible={confirmationVisible}
          onToggle={() => setConfirmationVisible((visible) => !visible)}
        />
        <button className="primary-button" type="submit" disabled={isSubmitting}>
          {isSubmitting ? 'در حال ارسال اطلاعات...' : <>ثبت‌نام <UserPlus size={17} aria-hidden="true" /></>}
        </button>
      </form>
      <p className="auth-card__footer">
        حساب دارید؟ <Link to="/login">وارد شوید</Link>
      </p>
    </AuthCard>
  )
}
