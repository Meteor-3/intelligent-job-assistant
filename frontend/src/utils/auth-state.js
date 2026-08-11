export function hasUsableToken(token) {
  if (typeof token !== 'string' || token.trim() === '') {
    return false
  }

  const segments = token.split('.')
  if (segments.length !== 3) {
    return false
  }

  try {
    const payload = JSON.parse(decodeBase64Url(segments[1]))
    const exp = payload?.exp

    if (typeof exp !== 'number') {
      return true
    }

    return exp * 1000 > Date.now()
  } catch {
    return false
  }
}

export function getStoredToken() {
  return localStorage.getItem('token') || ''
}

export function hasUsableStoredToken() {
  return hasUsableToken(getStoredToken())
}

export function clearStoredTokenIfInvalid() {
  const token = getStoredToken()
  if (!token) {
    return false
  }

  if (hasUsableToken(token)) {
    return false
  }

  localStorage.removeItem('token')
  localStorage.removeItem('token_type')
  return true
}

export function shouldClearAuthForError(error) {
  const status = error?.response?.status
  return status === 401 || status === 403
}

function decodeBase64Url(value) {
  const normalized = value.replace(/-/g, '+').replace(/_/g, '/')
  const padded = normalized.padEnd(normalized.length + ((4 - normalized.length % 4) % 4), '=')

  if (typeof atob === 'function') {
    return atob(padded)
  }

  return Buffer.from(padded, 'base64').toString('utf8')
}
