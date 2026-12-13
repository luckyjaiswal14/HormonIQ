import { zodResolver } from '@hookform/resolvers/zod'
import { motion } from 'framer-motion'
import { ArrowLeft, Check, FlaskConical, KeyRound, Stethoscope, Microscope, User as UserIcon, X } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { toast } from 'sonner'
import { z } from 'zod'
import { Button, Field, Input, Logo, Notice, Select } from '@/components/ui'
import { api } from '@/lib/api'
import { useAuth, type Role } from '@/lib/auth'
import { cn } from '@/lib/utils'

const pwRules = [
  ['At least 10 characters', (p: string) => p.length >= 10], ['A lowercase letter', (p: string) => /[a-z]/.test(p)],
  ['An uppercase letter', (p: string) => /[A-Z]/.test(p)], ['A digit', (p: string) => /\d/.test(p)],
] as const
const pwSchema = z.string().refine((p) => pwRules.every(([, f]) => f(p)), 'Password does not meet the requirements')

function Shell({ title, sub, children }: { title: string; sub: string; children: ReactNode }) {
  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <div className="relative hidden overflow-hidden bg-navy p-12 text-white lg:flex lg:flex-col lg:justify-between">
        <div className="absolute inset-0 grid-bg opacity-40" /><div className="absolute -right-24 top-1/3 h-96 w-96 rounded-full bg-brand/30 blur-3xl" /><div className="absolute -left-20 bottom-0 h-72 w-72 rounded-full bg-cyan2/20 blur-3xl" />
        <Link to="/" className="relative flex items-center gap-3"><Logo size={40} /><span className="font-display text-xl font-bold">Hormon<span className="text-cyan2">IQ</span></span></Link>
        <div className="relative max-w-md">
          <motion.h2 initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} className="text-4xl font-extrabold leading-tight">Understand your hormonal health. <span className="text-cyan2">Simulate your future.</span></motion.h2>
          <p className="mt-4 text-slate-300">An explainable-AI research platform that fuses clinical, hormonal, lifestyle, psychological and ultrasound data into a Digital Hormonal Twin.</p>
        </div>
        <p className="relative text-xs text-slate-400">University research prototype · not a medical device · outputs are not diagnoses.</p>
      </div>
      <div className="flex items-center justify-center p-6 sm:p-12">
        <div className="w-full max-w-md">
          <Link to="/" className="mb-8 inline-flex items-center gap-1 text-sm text-muted hover:text-fg"><ArrowLeft className="h-4 w-4" />Back to home</Link>
          <h1 className="text-3xl font-bold">{title}</h1><p className="mb-6 mt-1 text-sm text-muted">{sub}</p>{children}
        </div>
      </div>
    </div>
  )
}

export function DemoButtons() {
  const { demo } = useAuth(); const nav = useNavigate(); const [busy, setBusy] = useState<Role | null>(null)
  const go = async (r: Role) => { setBusy(r); try { await demo(r); nav('/app') } catch (e: any) { toast.error(e.message) } finally { setBusy(null) } }
  const items: [Role, string, any][] = [['patient', 'Patient', UserIcon], ['clinician', 'Clinician', Stethoscope], ['research_admin', 'Research admin', Microscope]]
  return (
    <div className="rounded-2xl border border-dashed border-warn/60 bg-warn/5 p-4">
      <p className="mb-3 flex items-center gap-2 text-sm font-semibold"><FlaskConical className="h-4 w-4 text-warn" />Presentation demo — synthetic data only</p>
      <div className="grid grid-cols-3 gap-2">
        {items.map(([r, l, I]) => <Button key={r} type="button" variant="outline" size="sm" loading={busy === r} onClick={() => go(r)} className="flex-col h-16 gap-1 text-xs"><I className="h-4 w-4 text-brand" />{l}</Button>)}
      </div>
      <p className="mt-2 text-[11px] text-muted">One-click access to clearly labelled synthetic patients. No external services or credentials needed.</p>
    </div>
  )
}

export function Login() {
  const { login } = useAuth(); const nav = useNavigate(); const loc = useLocation()
  const { register, handleSubmit, formState: { errors, isSubmitting }, setError } = useForm<{ email: string; password: string }>({ resolver: zodResolver(z.object({ email: z.string().email('Enter a valid e-mail'), password: z.string().min(1, 'Enter your password') })) })
  const submit = handleSubmit(async (v) => { try { await login(v.email, v.password); nav((loc.state as any)?.from ?? '/app') } catch (e: any) { setError('root', { message: e.message }) } })
  return (
    <Shell title="Welcome back" sub="Log in to your HormonIQ workspace.">
      <form onSubmit={submit} className="space-y-4" noValidate>
        {errors.root && <p role="alert" className="rounded-lg border border-alert/30 bg-alert/10 px-3 py-2 text-sm text-alert">{errors.root.message}</p>}
        <Field label="E-mail" error={errors.email?.message}><Input type="email" autoComplete="email" {...register('email')} /></Field>
        <Field label="Password" error={errors.password?.message}><Input type="password" autoComplete="current-password" {...register('password')} /></Field>
        <div className="text-right"><Link to="/forgot-password" className="text-sm text-brand hover:underline">Forgot password?</Link></div>
        <Button type="submit" className="w-full" size="lg" loading={isSubmitting}>Log in</Button>
      </form>
      <div className="my-6"><DemoButtons /></div>
      <p className="text-center text-sm text-muted">New here? <Link to="/signup" className="font-semibold text-brand hover:underline">Create an account</Link></p>
    </Shell>
  )
}

export function Signup() {
  const { register: signup } = useAuth(); const nav = useNavigate()
  const schema = z.object({ full_name: z.string().min(2, 'Enter your name'), email: z.string().email('Enter a valid e-mail'), password: pwSchema, role: z.enum(['patient', 'clinician']), consent: z.literal(true, { error: 'You must accept the privacy notice' }) })
  const { register, handleSubmit, watch, formState: { errors, isSubmitting }, setError } = useForm<z.infer<typeof schema>>({ resolver: zodResolver(schema), defaultValues: { role: 'patient' } as any })
  const pw = watch('password') ?? ''
  const submit = handleSubmit(async (v) => { try { await signup({ ...v, consent_privacy: true }); toast.success('Account created'); nav('/app') } catch (e: any) { setError('root', { message: e.message }) } })
  return (
    <Shell title="Create your account" sub="Start your health intelligence journey.">
      <form onSubmit={submit} className="space-y-4" noValidate>
        {errors.root && <p role="alert" className="rounded-lg border border-alert/30 bg-alert/10 px-3 py-2 text-sm text-alert">{errors.root.message}</p>}
        <Field label="Full name" error={errors.full_name?.message}><Input autoComplete="name" {...register('full_name')} /></Field>
        <Field label="E-mail" error={errors.email?.message}><Input type="email" autoComplete="email" {...register('email')} /></Field>
        <Field label="Password" error={errors.password?.message}><Input type="password" autoComplete="new-password" {...register('password')} /></Field>
        <ul className="grid grid-cols-2 gap-1 text-xs">{pwRules.map(([l, f]) => <li key={l} className={cn('flex items-center gap-1.5', f(pw) ? 'text-ok' : 'text-muted')}>{f(pw) ? <Check className="h-3.5 w-3.5" /> : <X className="h-3.5 w-3.5" />}{l}</li>)}</ul>
        <Field label="I am a…" hint="Research Administrator accounts are provisioned by the study team, not self-registered. Clinician accounts here are unverified prototype accounts.">
          <Select {...register('role')}><option value="patient">Patient / individual</option><option value="clinician">Clinician</option></Select></Field>
        <label className="flex items-start gap-2 text-sm"><input type="checkbox" className="mt-1 h-4 w-4 accent-brand" {...register('consent')} />
          <span>I have read the <a href="/#privacy" className="text-brand underline" target="_blank">privacy &amp; safety notice</a> and understand this is a research prototype whose outputs are not medical diagnoses.</span></label>
        {errors.consent && <p role="alert" className="text-xs text-alert">{errors.consent.message}</p>}
        <Button type="submit" className="w-full" size="lg" loading={isSubmitting}>Create account</Button>
      </form>
      <p className="mt-6 text-center text-sm text-muted">Already registered? <Link to="/login" className="font-semibold text-brand hover:underline">Log in</Link></p>
    </Shell>
  )
}

export function Forgot() {
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<{ email: string }>({ resolver: zodResolver(z.object({ email: z.string().email('Enter a valid e-mail') })) })
  const [res, setRes] = useState<any>(null)
  const submit = handleSubmit(async (v) => { try { setRes(await api('/auth/forgot-password', { body: v, auth: false })) } catch (e: any) { toast.error(e.message) } })
  return (
    <Shell title="Reset your password" sub="Enter your account e-mail to receive a reset link.">
      {res ? (
        <div className="space-y-4"><Notice tone="info" title="Request received">{res.message}</Notice>
          {res.dev_reset_token && <Notice tone="demo" title="Development mode"><p>No e-mail service is configured, so the reset token is shown here instead of being e-mailed.</p>
            <Link to={`/reset-password?token=${res.dev_reset_token}`}><Button className="mt-3" size="sm"><KeyRound className="h-4 w-4" />Continue to reset</Button></Link></Notice>}
        </div>
      ) : (
        <form onSubmit={submit} className="space-y-4" noValidate><Field label="E-mail" error={errors.email?.message}><Input type="email" {...register('email')} /></Field><Button type="submit" className="w-full" size="lg" loading={isSubmitting}>Send reset link</Button></form>
      )}
      <p className="mt-6 text-center text-sm text-muted"><Link to="/login" className="text-brand hover:underline">Back to log in</Link></p>
    </Shell>
  )
}

export function Reset() {
  const [sp] = useSearchParams(); const nav = useNavigate()
  const schema = z.object({ password: pwSchema, confirm: z.string() }).refine((v) => v.password === v.confirm, { path: ['confirm'], message: 'Passwords do not match' })
  const { register, handleSubmit, watch, formState: { errors, isSubmitting } } = useForm<z.infer<typeof schema>>({ resolver: zodResolver(schema) })
  const pw = watch('password') ?? ''
  const submit = handleSubmit(async (v) => { try { await api('/auth/reset-password', { body: { token: sp.get('token') ?? '', password: v.password }, auth: false }); toast.success('Password updated. Please log in.'); nav('/login') } catch (e: any) { toast.error(e.message) } })
  return (
    <Shell title="Choose a new password" sub="Your reset link is single-use and expires after 30 minutes.">
      <form onSubmit={submit} className="space-y-4" noValidate>
        <Field label="New password" error={errors.password?.message}><Input type="password" autoComplete="new-password" {...register('password')} /></Field>
        <ul className="grid grid-cols-2 gap-1 text-xs">{pwRules.map(([l, f]) => <li key={l} className={cn('flex items-center gap-1.5', f(pw) ? 'text-ok' : 'text-muted')}>{f(pw) ? <Check className="h-3.5 w-3.5" /> : <X className="h-3.5 w-3.5" />}{l}</li>)}</ul>
        <Field label="Confirm password" error={errors.confirm?.message}><Input type="password" autoComplete="new-password" {...register('confirm')} /></Field>
        <Button type="submit" className="w-full" size="lg" loading={isSubmitting}>Update password</Button>
      </form>
    </Shell>
  )
}
