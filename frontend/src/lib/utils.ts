import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'

export const cn = (...i: ClassValue[]) => twMerge(clsx(i))
export const pct = (v: number, d = 0) => `${(v * 100).toFixed(d)}%`
export const fmtDate = (s?: string | null) => (s ? new Date(s).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' }) : '—')
export const fmtNum = (v: number | null | undefined, d = 1) => (v == null || Number.isNaN(v) ? '—' : Number(v).toFixed(d).replace(/\.0+$/, ''))
export const titleCase = (s: string) => s.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())
export const COLORS = { brand: '#3978F6', cyan: '#69D4F2', ok: '#16A394', warn: '#E8A33A', alert: '#E76F7A', navy: '#101828', clinical: '#173B66', violet: '#7A5AF8' }
export const SERIES = [COLORS.brand, COLORS.ok, COLORS.warn, COLORS.alert, COLORS.violet, COLORS.cyan]

export function downloadCsv(name: string, rows: Record<string, unknown>[]) {
  if (!rows.length) return
  const cols = Object.keys(rows[0])
  const esc = (v: unknown) => `"${String(v ?? '').replace(/"/g, '""')}"`
  const blob = new Blob([[cols.join(','), ...rows.map((r) => cols.map((c) => esc(r[c])).join(','))].join('\n')], { type: 'text/csv' })
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name; a.click(); URL.revokeObjectURL(a.href)
}
export const RISK_LABEL: Record<string, string> = { lower_association: 'Lower', intermediate: 'Intermediate', higher_association: 'Higher' }
export const riskColor = (c?: string) => (c === 'higher_association' ? COLORS.alert : c === 'intermediate' ? COLORS.warn : COLORS.ok)
