import assert from 'node:assert/strict'
import test from 'node:test'
import {
  normalizeRegistrationInput,
  validateLogin,
  validateRegistration,
} from '../src/services/auth-validation.ts'

test('registration trims and lowercases username and email', () => {
  const normalized = normalizeRegistrationInput({
    first_name: ' Sara ',
    last_name: ' Ahmadi ',
    username: ' Sara_A ',
    email: ' SARA@EXAMPLE.COM ',
    phone_country: '',
    phone_number: '',
    password: 'StrongPass123!',
    password_confirm: 'StrongPass123!',
  })

  assert.equal(normalized.username, 'sara_a')
  assert.equal(normalized.email, 'sara@example.com')
})

test('registration validates required names, email, password, and confirmation', () => {
  const errors = validateRegistration({
    first_name: '',
    last_name: 'Ahmadi',
    username: 'sara',
    email: 'not-an-email',
    phone_country: '',
    phone_number: '',
    password: 'short',
    password_confirm: 'different',
  })

  assert.ok(errors.first_name)
  assert.ok(errors.email)
  assert.ok(errors.password)
  assert.ok(errors.password_confirm)
})

test('registration requires a country code when an optional phone is supplied', () => {
  const errors = validateRegistration({
    first_name: 'Sara',
    last_name: 'Ahmadi',
    username: 'sara',
    email: 'sara@example.com',
    phone_country: '',
    phone_number: '9123456789',
    password: 'StrongPass123!',
    password_confirm: 'StrongPass123!',
  })

  assert.ok(errors.phone_country)
})

test('phone input normalizes Persian digits and rejects malformed country or number formats', () => {
  const valid = normalizeRegistrationInput({
    first_name: 'Sara',
    last_name: 'Ahmadi',
    username: 'sara',
    email: 'sara@example.com',
    phone_country: 'ir',
    phone_number: '۰۹۱۲۳۴۵۶۷۸۹',
    password: 'StrongPass123!',
    password_confirm: 'StrongPass123!',
  })
  const invalid = validateRegistration({ ...valid, phone_country: 'I', phone_number: 'abc' })

  assert.equal(valid.phone_country, 'IR')
  assert.equal(valid.phone_number, '09123456789')
  assert.ok(invalid.phone_country)
  assert.ok(invalid.phone_number)
})

test('login requires an identifier and password', () => {
  const errors = validateLogin({ identifier: ' ', password: '' })

  assert.ok(errors.identifier)
  assert.ok(errors.password)
})
