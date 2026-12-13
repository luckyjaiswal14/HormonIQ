import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { api, setUnauthorizedHandler, tokenStore } from './api'

export type Role = 'patient' | 'clinician' | 'research_admin'
export interface User { id: string; email: string; full_name: string; role: Role; is_demo: boolean; patient_id: string | null }
interface Ctx { user: User | null; loading: boolean; login: (e: string, p: string) => Promise<User>; demo: (r: Role) => Promise<User>; register: (b: any) => Promise<User>; logout: () => Promise<void> }
const AuthCtx = createContext<Ctx>(null as any)
export const useAuth = () => useContext(AuthCtx)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(!!tokenStore.get())
  const qc = useQueryClient()
  const clear = useCallback(() => { tokenStore.clear(); setUser(null); qc.clear() }, [qc])
  useEffect(() => { setUnauthorizedHandler(clear) }, [clear])
  useEffect(() => {
    if (!tokenStore.get()) return
    api<User>('/auth/me').then(setUser).catch(clear).finally(() => setLoading(false))
  }, [clear])
  const start = (s: { access_token: string; user: User }) => { qc.clear(); tokenStore.set(s.access_token); setUser(s.user); return s.user }
  const value = useMemo<Ctx>(() => ({
    user, loading,
    login: async (email, password) => start(await api('/auth/login', { body: { email, password }, auth: false })),
    demo: async (role) => start(await api('/auth/demo-login', { body: { role }, auth: false })),
    register: async (b) => start(await api('/auth/register', { body: b, auth: false })),
    logout: async () => { try { await api('/auth/logout', { method: 'POST' }) } catch { /* already invalid */ } clear() },
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }), [user, loading, clear])
  return <AuthCtx.Provider value={value}>{children}</AuthCtx.Provider>
}
