/**
 * Format ISO-8601 datetime strings consistently in Asia/Shanghai (UTC+8).
 */
function getShanghaiParts(iso: string) {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) {
    return null
  }
  const formatter = new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  })
  const parts = formatter.formatToParts(date)
  const map: Record<string, string> = {}
  for (const p of parts) {
    map[p.type] = p.value
  }
  return {
    year: map.year || '',
    month: map.month || '',
    day: map.day || '',
    hour: map.hour === '24' ? '00' : map.hour || '',
    minute: map.minute || '',
  }
}

export function formatHeroDate(iso: string): { dateText: string; timeText: string } {
  const p = getShanghaiParts(iso)
  if (!p) {
    return { dateText: iso, timeText: '' }
  }
  return {
    dateText: `${p.year}.${p.month}.${p.day}`,
    timeText: `${p.hour}:${p.minute}`,
  }
}

export function formatDateTimeCn(iso: string | null | undefined): string {
  if (!iso) return '—'
  const p = getShanghaiParts(iso)
  if (!p) return iso
  return `${p.year}.${p.month}.${p.day} ${p.hour}:${p.minute}`
}

/** Convert ISO string into `YYYY-MM-DDTHH:mm` in Asia/Shanghai for <input type="datetime-local"> */
export function isoToShanghaiLocalInput(iso: string): string {
  const p = getShanghaiParts(iso)
  if (!p) return ''
  return `${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}`
}

/** Convert `<input type="datetime-local">` value assumed to be Beijing time into ISO with +08:00 */
export function shanghaiLocalInputToIso(localVal: string): string {
  const trimmed = localVal.trim()
  if (!trimmed) return ''
  return trimmed.length === 16 ? `${trimmed}:00+08:00` : `${trimmed}+08:00`
}
