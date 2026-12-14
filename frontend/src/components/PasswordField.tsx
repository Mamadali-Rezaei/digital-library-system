import type { ChangeEvent } from 'react'
import { Eye, EyeOff, LockKeyhole } from 'lucide-react'

interface PasswordFieldProps {
  id: string
  label: string
  value: string
  onChange(event: ChangeEvent<HTMLInputElement>): void
  autoComplete: 'current-password' | 'new-password'
  error?: string
  visible: boolean
  onToggle(): void
}

export function PasswordField({
  id,
  label,
  value,
  onChange,
  autoComplete,
  error,
  visible,
  onToggle,
}: PasswordFieldProps) {
  const errorId = `${id}-error`
  return (
    <div className="form-field">
      <label htmlFor={id}>{label}</label>
      <div className="password-field">
        <div className="input-with-icon">
          <LockKeyhole size={17} aria-hidden="true" />
          <input
            id={id}
            name={id}
            type={visible ? 'text' : 'password'}
            value={value}
            onChange={onChange}
            autoComplete={autoComplete}
            aria-invalid={Boolean(error)}
            aria-describedby={error ? errorId : undefined}
          />
        </div>
        <button
          className="password-field__toggle"
          type="button"
          aria-label={visible ? 'پنهان کردن رمز عبور' : 'نمایش رمز عبور'}
          onClick={onToggle}
        >
          {visible ? <EyeOff size={17} aria-hidden="true" /> : <Eye size={17} aria-hidden="true" />}
        </button>
      </div>
      {error && <p className="field-error" id={errorId}>{error}</p>}
    </div>
  )
}
