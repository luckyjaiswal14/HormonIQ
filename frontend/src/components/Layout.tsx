import { AnimatePresence, motion } from 'framer-motion'
import { Activity, BarChart3, Beaker, Brain, ClipboardList, FileText, FlaskConical, Home, LogOut, Menu, Moon, ScanLine, Search, Settings2, ShieldCheck, Stethoscope, Sun, User as UserIcon, Users, X, Dna, Database } from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { toast } from 'sonner'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '@/lib/api'
import { useAuth, type Role } from '@/lib/auth'
import { usePatient } from '@/lib/patient'
import { useTheme } from '@/lib/theme'
import { cn } from '@/lib/utils'
import { Badge, Logo, Menu as DMenu, MenuItem, MenuLabel, MenuSep, Skeleton, SyntheticBadge } from './ui'

interface NavItem { to: string; label: string; icon: any; roles: Role[]; end?: boolean; keywords?: string }
export const NAV: NavItem[] = [
  { to: '/app', label: 'Dashboard', icon: Home, roles: ['patient', 'clinician', 'research_admin'], end: true, keywords: 'home overview' },
  { to: '/app/patients', label: 'Patients', icon: Users, roles: ['clinician', 'research_admin'], keywords: 'records list cohort' },
  { to: '/app/cdss', label: 'Clinical Decision Support', icon: Stethoscope, roles: ['clinician'], keywords: 'cdss review notes' },
  { to: '/app/profile', label: 'Patient Profile', icon: UserIcon, roles: ['patient', 'clinician'], keywords: 'profile history' },
  { to: '/app/data', label: 'Health Data Entry', icon: ClipboardList, roles: ['patient', 'clinician'], keywords: 'clinical hormonal lifestyle psychological wizard' },
  { to: '/app/ultrasound', label: 'Ultrasound', icon: ScanLine, roles: ['patient', 'clinician', 'research_admin'], keywords: 'upload scan image' },
  { to: '/app/risk', label: 'Risk Assessment', icon: Activity, roles: ['patient', 'clinician', 'research_admin'], keywords: 'prediction pcos' },
  { to: '/app/twin', label: 'Digital Hormonal Twin', icon: Dna, roles: ['patient', 'clinician', 'research_admin'], keywords: 'simulation what-if forecast scenario' },
  { to: '/app/xai', label: 'Explainable AI', icon: Brain, roles: ['patient', 'clinician', 'research_admin'], keywords: 'shap lime grad-cam explanation' },
  { to: '/app/analytics', label: 'Analytics', icon: BarChart3, roles: ['patient', 'clinician', 'research_admin'], keywords: 'charts trends' },
  { to: '/app/reports', label: 'Health Reports', icon: FileText, roles: ['patient', 'clinician'], keywords: 'pdf download' },
  { to: '/app/research', label: 'Research Results', icon: Beaker, roles: ['patient', 'clinician', 'research_admin'], keywords: 'metrics accuracy ablation roc' },
  { to: '/app/privacy', label: 'Privacy & Consent', icon: ShieldCheck, roles: ['patient'], keywords: 'consent access share' },
  { to: '/app/admin', label: 'Audit & Admin', icon: Database, roles: ['research_admin'], keywords: 'audit logs' },
]

function SideNav({ onNavigate }: { onNavigate?: () => void }) {
  const { user } = useAuth()
  const items = NAV.filter((n) => user && n.roles.includes(user.role))
  return (
    <nav aria-label="Main" className="flex-1 space-y-0.5 overflow-y-auto px-3 py-2">
      {items.map((n) => (
        <NavLink key={n.to} to={n.to} end={n.end} onClick={onNavigate}
          className={({ isActive }) => cn('group relative flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium text-slate-300 transition hover:bg-white/5 hover:text-white', isActive && 'bg-white/10 text-white')}>
          {({ isActive }) => (<>
            {isActive && <motion.span layoutId="nav-active" className="absolute inset-y-1.5 left-0 w-1 rounded-full bg-cyan2" />}
            <n.icon className={cn('h-[18px] w-[18px] transition', isActive ? 'text-cyan2' : 'text-slate-400 group-hover:text-cyan2')} />{n.label}
          </>)}
        </NavLink>
      ))}
    </nav>
  )
}

function Brand() {
  return <div className="flex items-center gap-3 px-5 py-5"><Logo size={34} /><div><p className="font-display text-base font-bold leading-none text-white">Hormon<span className="text-cyan2">IQ</span></p><p className="mt-1 text-[10px] uppercase tracking-widest text-slate-400">Research CDSS prototype</p></div></div>
}

function CommandSearch() {
  const { user } = useAuth(); const { patients, setPatientId } = usePatient(); const nav = useNavigate()
  const [q, setQ] = useState(''); const [open, setOpen] = useState(false); const ref = useRef<HTMLInputElement>(null)
  useEffect(() => {
    const h = (e: KeyboardEvent) => { if ((e.key === '/' && !(e.target as HTMLElement).matches('input,textarea,select')) || (e.key === 'k' && (e.metaKey || e.ctrlKey))) { e.preventDefault(); ref.current?.focus() } }
    window.addEventListener('keydown', h); return () => window.removeEventListener('keydown', h)
  }, [])
  const results = useMemo(() => {
    const s = q.trim().toLowerCase(); if (!s) return []
    const pages = NAV.filter((n) => user && n.roles.includes(user.role) && `${n.label} ${n.keywords}`.toLowerCase().includes(s)).map((n) => ({ kind: 'page', label: n.label, to: n.to, icon: n.icon }))
    const pts = user?.role === 'patient' ? [] : patients.filter((p) => `${p.full_name} ${p.pseudonym}`.toLowerCase().includes(s)).slice(0, 5).map((p) => ({ kind: 'patient', label: p.full_name, to: `/app/patients/${p.id}`, id: p.id, icon: Users }))
    return [...pages.slice(0, 6), ...pts]
  }, [q, user, patients])
  const go = (r: any) => { if (r.id) setPatientId(r.id); nav(r.to); setQ(''); setOpen(false); ref.current?.blur() }
  return (
    <div className="relative w-full max-w-md">
      <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
      <input ref={ref} value={q} onChange={(e) => { setQ(e.target.value); setOpen(true) }} onFocus={() => setOpen(true)} onBlur={() => setTimeout(() => setOpen(false), 150)}
        onKeyDown={(e) => { if (e.key === 'Enter' && results[0]) go(results[0]); if (e.key === 'Escape') { setQ(''); ref.current?.blur() } }}
        placeholder="Search pages and patients…  ( / )" aria-label="Search" className="h-10 w-full rounded-xl border border-line bg-card pl-9 pr-3 text-sm placeholder:text-muted focus:border-brand focus:outline-none focus:ring-4 focus:ring-brand/10" />
      {open && q && (
        <div className="absolute left-0 right-0 top-12 z-50 overflow-hidden rounded-xl border border-line bg-card p-1.5 shadow-xl">
          {results.length === 0 ? <p className="px-3 py-3 text-sm text-muted">No matches</p> : results.map((r, i) => (
            <button key={i} onMouseDown={() => go(r)} className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-left text-sm hover:bg-soft"><r.icon className="h-4 w-4 text-brand" /><span className="flex-1">{r.label}</span><Badge>{r.kind}</Badge></button>
          ))}
        </div>
      )}
    </div>
  )
}

export default function Layout() {
  const { user, logout, demo } = useAuth(); const { dark, toggle } = useTheme(); const { patients, patientId, setPatientId, current, isLoading } = usePatient()
  const [open, setOpen] = useState(false); const loc = useLocation(); const nav = useNavigate(); const qc = useQueryClient()
  useEffect(() => setOpen(false), [loc.pathname])
  const reset = useMutation({ mutationFn: () => api('/demo/reset', { method: 'POST' }), onSuccess: () => { qc.invalidateQueries(); toast.success('Synthetic demo data was regenerated') }, onError: (e: any) => toast.error(e.message) })
  const synthetic = user?.is_demo || current?.is_synthetic
  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col bg-navy lg:flex"><Brand /><SideNav />
        <div className="m-3 rounded-xl bg-white/5 p-3 text-[11px] leading-relaxed text-slate-400">Research prototype. Outputs are not medical diagnoses and do not replace a clinician.</div></aside>
      <AnimatePresence>{open && (<>
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="fixed inset-0 z-40 bg-navy/60 lg:hidden" onClick={() => setOpen(false)} />
        <motion.aside initial={{ x: -280 }} animate={{ x: 0 }} exit={{ x: -280 }} transition={{ type: 'spring', damping: 28, stiffness: 300 }} className="fixed inset-y-0 left-0 z-50 flex w-72 flex-col bg-navy lg:hidden">
          <button onClick={() => setOpen(false)} className="absolute right-3 top-4 rounded-lg p-1.5 text-slate-300 hover:bg-white/10" aria-label="Close menu"><X className="h-5 w-5" /></button>
          <Brand /><SideNav onNavigate={() => setOpen(false)} /></motion.aside></>)}</AnimatePresence>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex items-center gap-3 border-b border-line bg-bg/80 px-4 py-3 backdrop-blur-xl sm:px-6">
          <button className="rounded-xl p-2 hover:bg-soft lg:hidden" onClick={() => setOpen(true)} aria-label="Open menu"><Menu className="h-5 w-5" /></button>
          <CommandSearch />
          <div className="ml-auto flex items-center gap-2">
            {user?.role !== 'patient' && (isLoading ? <Skeleton className="h-10 w-48" /> : patients.length > 0 && (
              <select aria-label="Select patient" value={patientId ?? ''} onChange={(e) => setPatientId(e.target.value)} className="h-10 max-w-[200px] rounded-xl border border-line bg-card px-3 text-sm focus:border-brand focus:outline-none">
                {patients.map((p) => <option key={p.id} value={p.id}>{p.full_name}</option>)}
              </select>))}
            <button onClick={toggle} className="rounded-xl p-2.5 text-muted hover:bg-soft hover:text-fg" aria-label={dark ? 'Switch to light mode' : 'Switch to dark mode'}>{dark ? <Sun className="h-[18px] w-[18px]" /> : <Moon className="h-[18px] w-[18px]" />}</button>
            <DMenu trigger={<button className="flex items-center gap-2 rounded-xl border border-line bg-card py-1.5 pl-1.5 pr-3 hover:bg-soft" aria-label="Account menu">
              <span className="grid h-7 w-7 place-items-center rounded-lg bg-gradient-to-br from-brand to-cyan2 text-xs font-bold text-white">{user?.full_name?.[0]}</span>
              <span className="hidden text-left text-xs leading-tight sm:block"><b className="block max-w-[120px] truncate">{user?.full_name}</b><span className="capitalize text-muted">{user?.role.replace('_', ' ')}</span></span></button>}>
              <MenuLabel>Account</MenuLabel>
              {user?.role === 'patient' && <MenuItem onSelect={() => nav('/app/profile')}><UserIcon className="h-4 w-4" />My profile</MenuItem>}
              {user?.role === 'patient' && <MenuItem onSelect={() => nav('/app/privacy')}><ShieldCheck className="h-4 w-4" />Privacy & consent</MenuItem>}
              <MenuItem onSelect={toggle}>{dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}{dark ? 'Light mode' : 'Dark mode'}</MenuItem>
              {user?.is_demo && user.role !== 'patient' && <MenuItem onSelect={() => reset.mutate()}><FlaskConical className="h-4 w-4" />Reset synthetic demo data</MenuItem>}
              {user?.is_demo && <><MenuSep /><MenuLabel>Switch demo role</MenuLabel>
                {(['patient', 'clinician', 'research_admin'] as Role[]).filter((r) => r !== user.role).map((r) => <MenuItem key={r} onSelect={async () => { await demo(r); nav('/app') }}><Settings2 className="h-4 w-4" />Demo {r.replace('_', ' ')}</MenuItem>)}</>}
              <MenuSep /><MenuItem danger onSelect={async () => { await logout(); nav('/') }}><LogOut className="h-4 w-4" />Log out</MenuItem>
            </DMenu>
          </div>
        </header>
        {synthetic && <div className="flex flex-wrap items-center justify-center gap-2 bg-warn px-4 py-1.5 text-center text-xs font-bold tracking-wide text-navy"><FlaskConical className="h-3.5 w-3.5" />SYNTHETIC DEMONSTRATION DATA — no real patient information is shown</div>}
        <main className="mx-auto w-full max-w-[1400px] flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <AnimatePresence mode="wait"><motion.div key={loc.pathname} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.18 }}><Outlet /></motion.div></AnimatePresence>
        </main>
        <footer className="border-t border-line px-6 py-4 text-center text-[11px] text-muted">HormonIQ is a university research prototype for education and research. It is not a medical device, does not provide diagnoses, and makes no HIPAA/GDPR compliance claim.</footer>
      </div>
    </div>
  )
}
