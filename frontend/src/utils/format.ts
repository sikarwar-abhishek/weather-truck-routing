export function formatDuration(minutes: number): string {
  const m = Math.round(Math.abs(minutes))
  const h = Math.floor(m / 60)
  return h === 0 ? `${m} min` : `${h} h ${String(m % 60).padStart(2, '0')} min`
}

export const formatMiles = (miles: number): string => `${miles.toLocaleString('en-US', { maximumFractionDigits: 1 })} mi`

export function formatDelta(minutes: number): string {
  if (Math.round(minutes) === 0) return 'Fastest'
  return `+${formatDuration(minutes)} vs fastest`
}

export function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString('en-US', {
    weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit',
  })
}

export const formatRate = (value: number, unit: string): string => `${value.toFixed(unit === 'mph' ? 0 : 2)} ${unit}`
