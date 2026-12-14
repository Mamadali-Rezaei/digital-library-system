export interface RegistrationInput {
  first_name: string
  last_name: string
  username: string
  email: string
  phone_country: string
  phone_number: string
  password: string
  password_confirm: string
}

export interface LoginInput {
  identifier: string
  password: string
}

export type RegistrationErrors = Partial<Record<keyof RegistrationInput, string>>
export type LoginErrors = Partial<Record<keyof LoginInput, string>>

function normalizePhoneNumber(phoneNumber: string): string {
  return phoneNumber.trim()
    .replace(/[\u06f0-\u06f9]/g, (digit) => String(digit.charCodeAt(0) - 0x06f0))
    .replace(/[\u0660-\u0669]/g, (digit) => String(digit.charCodeAt(0) - 0x0660))
}

export function normalizeRegistrationInput(input: RegistrationInput): RegistrationInput {
  return {
    ...input,
    first_name: input.first_name.trim(),
    last_name: input.last_name.trim(),
    username: input.username.trim().toLocaleLowerCase(),
    email: input.email.trim().toLocaleLowerCase(),
    phone_country: input.phone_country.trim().toUpperCase(),
    phone_number: normalizePhoneNumber(input.phone_number),
  }
}

export function validateRegistration(input: RegistrationInput): RegistrationErrors {
  const value = normalizeRegistrationInput(input)
  const errors: RegistrationErrors = {}
  const lettersAndSpaces = /^[\p{L}\s]+$/u
  const validEmail = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

  if (!value.first_name) errors.first_name = 'وارد کردن نام الزامی است.'
  else if (!lettersAndSpaces.test(value.first_name)) {
    errors.first_name = 'نام فقط می‌تواند شامل حروف و فاصله باشد.'
  }

  if (!value.last_name) errors.last_name = 'وارد کردن نام خانوادگی الزامی است.'
  else if (!lettersAndSpaces.test(value.last_name)) {
    errors.last_name = 'نام خانوادگی فقط می‌تواند شامل حروف و فاصله باشد.'
  }

  if (!value.username) errors.username = 'وارد کردن نام کاربری الزامی است.'
  if (!value.email) errors.email = 'وارد کردن ایمیل الزامی است.'
  else if (!validEmail.test(value.email)) errors.email = 'ایمیل معتبر نیست.'
  if (value.phone_number) {
    if (!/^[A-Z]{2}$/.test(value.phone_country)) {
      errors.phone_country = 'کد کشور باید شامل دو حرف باشد.'
    }
    const phoneDigits = value.phone_number.replace(/\D/g, '')
    if (
      !/^\+?[\d\s()-]+$/.test(value.phone_number) ||
      phoneDigits.length < 7 ||
      phoneDigits.length > 15
    ) {
      errors.phone_number = 'شماره تلفن معتبر نیست.'
    }
  }
  if (!value.password) errors.password = 'وارد کردن رمز عبور الزامی است.'
  else if (value.password.length < 8) {
    errors.password = 'رمز عبور باید حداقل ۸ کاراکتر باشد.'
  }
  if (!value.password_confirm) {
    errors.password_confirm = 'تکرار رمز عبور الزامی است.'
  } else if (value.password_confirm !== value.password) {
    errors.password_confirm = 'تکرار رمز عبور با رمز عبور یکسان نیست.'
  }

  return errors
}

export function validateLogin(input: LoginInput): LoginErrors {
  const errors: LoginErrors = {}
  if (!input.identifier.trim()) errors.identifier = 'نام کاربری یا ایمیل را وارد کنید.'
  if (!input.password) errors.password = 'وارد کردن رمز عبور الزامی است.'
  return errors
}
