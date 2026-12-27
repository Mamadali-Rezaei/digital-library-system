import assert from 'node:assert/strict'
import test from 'node:test'
import {
  clearAuthSession,
  readAuthSession,
  writeAuthSession,
} from '../src/services/auth-session.ts'

function memoryStorage() {
  const values = new Map<string, string>()
  return {
    getItem: (key: string) => values.get(key) ?? null,
    setItem: (key: string, value: string) => values.set(key, value),
    removeItem: (key: string) => values.delete(key),
  }
}

const session = {
  tokens: { access: 'access-token', refresh: 'refresh-token' },
  user: {
    id: 1,
    first_name: 'Sara',
    last_name: 'Ahmadi',
    username: 'sara',
    email: 'sara@example.com',
    role: { name: 'Normal User', code: 'NORMAL_USER' },
  },
}

test('session storage restores the user and both tokens after reload', () => {
  const storage = memoryStorage()
  writeAuthSession(session, storage)

  assert.deepEqual(readAuthSession(storage), session)
})

test('invalid persisted session is cleared instead of trusted', () => {
  const storage = memoryStorage()
  storage.setItem('github-guide.auth.v1', '{invalid json')

  assert.equal(readAuthSession(storage), null)
  assert.equal(storage.getItem('github-guide.auth.v1'), null)
})

test('clearing a session removes persisted credentials', () => {
  const storage = memoryStorage()
  writeAuthSession(session, storage)
  clearAuthSession(storage)

  assert.equal(readAuthSession(storage), null)
})

test('blocked browser storage does not break login or logout state changes', () => {
  const blockedStorage = {
    getItem() { throw new Error('Storage access denied') },
    setItem() { throw new Error('Storage quota exceeded') },
    removeItem() { throw new Error('Storage access denied') },
  }

  assert.doesNotThrow(() => writeAuthSession(session, blockedStorage))
  assert.doesNotThrow(() => clearAuthSession(blockedStorage))
  assert.equal(readAuthSession(blockedStorage), null)
})
