import { locale } from './i18n'

export function formatDate(value) {
  if (!value) return '—'

  const [year, month, day] = String(value).slice(0, 10).split('-')
  if (!year || !month || !day) return '—'

  return locale.value === 'en'
    ? `${month}/${day}/${year}`
    : `${day}.${month}.${year}`
}

export function formatDateTime(value) {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'

  const pad = n => String(n).padStart(2, '0')
  const day = pad(date.getDate())
  const month = pad(date.getMonth() + 1)
  const year = date.getFullYear()
  const time = `${pad(date.getHours())}:${pad(date.getMinutes())}`

  return locale.value === 'en'
    ? `${month}/${day}/${year} ${time}`
    : `${day}.${month}.${year} ${time}`
}
