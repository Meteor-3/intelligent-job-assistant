export function mapObjectKeysDeep(obj, mapping) {
  if (!obj) return obj
  if (Array.isArray(obj)) return obj.map((item) => mapObjectKeysDeep(item, mapping))
  if (typeof obj !== 'object') return obj

  const result = {}
  for (const [key, value] of Object.entries(obj)) {
    const newKey = mapping[key] || key
    result[newKey] = mapObjectKeysDeep(value, mapping)
  }

  return result
}
