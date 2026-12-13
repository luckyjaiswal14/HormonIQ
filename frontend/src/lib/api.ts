const BASE = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, '') ?? ''
const KEY = 'hq-token'
export const tokenStore = {
  get: () => sessionStorage.getItem(KEY),
  set: (t: string) => sessionStorage.setItem(KEY, t),
  clear: () => sessionStorage.removeItem(KEY),
}

export class ApiError extends Error {
  status: number; detail: unknown; fields?: { field: string; message: string }[]
  constructor(status: number, message: string, detail?: unknown, fields?: { field: string; message: string }[]) { super(message); this.status = status; this.detail = detail; this.fields = fields }
}
let onUnauthorized: (() => void) | null = null
export const setUnauthorizedHandler = (fn: () => void) => { onUnauthorized = fn }

const NET_MSG = 'Cannot reach the HormonIQ API. Make sure the backend is running (use ./start.sh, or see the README) and that nothing else is using its port.'
async function send(url: string, init?: RequestInit) {
  try { return await fetch(url, init) } catch { throw new ApiError(0, NET_MSG) }
}

async function parse(res: Response) {
  if (res.ok) return res
  let body: any = null
  try { body = await res.json() } catch { /* not json */ }
  if (res.status === 401 && tokenStore.get() && !res.url.includes('/auth/login')) onUnauthorized?.()
  const d = body?.detail
  const unreachable = [502, 503, 504].includes(res.status) || (res.status === 404 && body === null)
  if (unreachable) throw new ApiError(res.status, NET_MSG)
  const msg = typeof d === 'string' ? d : d?.message ?? (body?.errors?.[0] ? `${body.errors[0].field}: ${body.errors[0].message}` : res.statusText)
  throw new ApiError(res.status, msg, d, body?.errors)
}

export async function api<T = any>(path: string, opts: { method?: string; body?: unknown; form?: FormData; auth?: boolean } = {}): Promise<T> {
  const headers: Record<string, string> = {}
  const t = tokenStore.get()
  if (t && opts.auth !== false) headers.Authorization = `Bearer ${t}`
  let body: BodyInit | undefined
  if (opts.form) body = opts.form
  else if (opts.body !== undefined) { headers['Content-Type'] = 'application/json'; body = JSON.stringify(opts.body) }
  const res = await parse(await send(`${BASE}/api${path}`, { method: opts.method ?? (body ? 'POST' : 'GET'), headers, body }))
  return res.headers.get('content-type')?.includes('json') ? res.json() : (res as any)
}

/** Fetch an authenticated binary (image / pdf) as a Blob. */
export async function apiBlob(path: string): Promise<Blob> {
  const t = tokenStore.get()
  const res = await parse(await send(`${BASE}/api${path}`, { headers: t ? { Authorization: `Bearer ${t}` } : {} }))
  return res.blob()
}
export async function downloadBlob(path: string, filename: string) {
  const b = await apiBlob(path); const a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = filename; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 4000)
}
