export function getSafeRedirect(redirect) {
  if (!redirect || typeof redirect !== 'string') {
    return '/'
  }

  const trimmed = redirect.trim()

  if (trimmed === '') {
    return '/'
  }

  if (!trimmed.startsWith('/')) {
    return '/'
  }

  if (trimmed.startsWith('//')) {
    return '/'
  }

  const authPaths = ['/login', '/register', '/forgot-password', '/reset-password']
  if (authPaths.includes(trimmed)) {
    return '/'
  }

  return trimmed
}
