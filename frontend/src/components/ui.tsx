import * as RTabs from '@radix-ui/react-tabs'
import * as RDialog from '@radix-ui/react-dialog'
import * as RTooltip from '@radix-ui/react-tooltip'
import * as RMenu from '@radix-ui/react-dropdown-menu'
import { cva, type VariantProps } from 'class-variance-authority'
import { AlertTriangle, FlaskConical, Info, Inbox, Loader2, ShieldAlert, Sparkles, X } from 'lucide-react'
import { forwardRef, type ButtonHTMLAttributes, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from 'react'
import { cn } from '@/lib/utils'

/* ───────── Button ───────── */
const btn = cva('inline-flex items-center justify-center gap-2 rounded-xl font-medium transition-all focus-visible:outline-none disabled:opacity-50 disabled:pointer-events-none active:scale-[.98] whitespace-nowrap', {
  variants: {
    variant: {
      primary: 'bg-brand text-white shadow-sm hover:bg-brand-600 hover:shadow-glow',
      secondary: 'bg-soft text-fg hover:bg-line',
      outline: 'border border-line bg-card text-fg hover:bg-soft',
      ghost: 'text-muted hover:bg-soft hover:text-fg',
      danger: 'bg-alert text-white hover:opacity-90',
      dark: 'bg-navy text-white hover:bg-clinical',
    },
    size: { sm: 'h-8 px-3 text-xs', md: 'h-10 px-4 text-sm', lg: 'h-12 px-6 text-base', icon: 'h-9 w-9' },
  },
  defaultVariants: { variant: 'primary', size: 'md' },
})
export interface BtnProps extends ButtonHTMLAttributes<HTMLButtonElement>, VariantProps<typeof btn> { loading?: boolean }
export const Button = forwardRef<HTMLButtonElement, BtnProps>(({ className, variant, size, loading, children, disabled, ...p }, ref) => (
  <button ref={ref} className={cn(btn({ variant, size }), className)} disabled={disabled || loading} {...p}>{loading && <Loader2 className="h-4 w-4 animate-spin" />}{children}</button>
))

/* ───────── Card ───────── */
export const Card = ({ className, children, ...p }: React.HTMLAttributes<HTMLDivElement>) => (
  <div className={cn('rounded-2xl border border-line bg-card shadow-card', className)} {...p}>{children}</div>
)
export const CardHeader = ({ title, subtitle, action, icon, className }: { title: ReactNode; subtitle?: ReactNode; action?: ReactNode; icon?: ReactNode; className?: string }) => (
  <div className={cn('flex items-start justify-between gap-3 px-5 pt-5', className)}>
    <div className="flex items-start gap-3 min-w-0">
      {icon && <div className="mt-0.5 grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-brand/10 text-brand">{icon}</div>}
      <div className="min-w-0"><h3 className="text-base font-semibold leading-tight">{title}</h3>{subtitle && <p className="mt-0.5 text-xs text-muted">{subtitle}</p>}</div>
    </div>
    {action}
  </div>
)
export const CardBody = ({ className, children }: { className?: string; children: ReactNode }) => <div className={cn('p-5', className)}>{children}</div>

/* ───────── Badge ───────── */
const badge = cva('inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold', {
  variants: { tone: {
    neutral: 'bg-soft text-muted', brand: 'bg-brand/10 text-brand', ok: 'bg-ok/10 text-ok', warn: 'bg-warn/15 text-[#b9770e] dark:text-warn', alert: 'bg-alert/10 text-alert',
    violet: 'bg-[#7A5AF8]/10 text-[#7A5AF8]', synthetic: 'bg-warn text-navy tracking-wide',
  } }, defaultVariants: { tone: 'neutral' },
})
export const Badge = ({ tone, className, children }: VariantProps<typeof badge> & { className?: string; children: ReactNode }) => <span className={cn(badge({ tone }), className)}>{children}</span>
export const SyntheticBadge = ({ className }: { className?: string }) => <span className={cn(badge({ tone: 'synthetic' }), 'uppercase text-[10px]', className)}><FlaskConical className="h-3 w-3" />Synthetic demonstration data</span>

/** Provenance chips used to keep five output classes visibly separate (CDSS requirement). */
export const PROVENANCE = {
  patient: { label: 'Patient-provided', tone: 'brand' }, lab: { label: 'Laboratory / imaging', tone: 'ok' }, model: { label: 'Model-derived', tone: 'violet' },
  sim: { label: 'Simulated projection', tone: 'warn' }, clin: { label: 'Clinician-entered', tone: 'neutral' },
} as const
export const Provenance = ({ kind }: { kind: keyof typeof PROVENANCE }) => <Badge tone={PROVENANCE[kind].tone as any}>{PROVENANCE[kind].label}</Badge>

/* ───────── Form ───────── */
const field = 'w-full rounded-xl border border-line bg-card px-3 text-sm text-fg placeholder:text-muted/70 transition focus:border-brand focus:ring-4 focus:ring-brand/10 focus:outline-none disabled:opacity-60'
export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(({ className, ...p }, ref) => <input ref={ref} className={cn(field, 'h-10', className)} {...p} />)
export const Textarea = forwardRef<HTMLTextAreaElement, TextareaHTMLAttributes<HTMLTextAreaElement>>(({ className, ...p }, ref) => <textarea ref={ref} className={cn(field, 'py-2 min-h-[88px]', className)} {...p} />)
export const Select = forwardRef<HTMLSelectElement, SelectHTMLAttributes<HTMLSelectElement>>(({ className, children, ...p }, ref) => <select ref={ref} className={cn(field, 'h-10 pr-8', className)} {...p}>{children}</select>)
export const Field = ({ label, error, hint, unit, help, children, className }: { label: ReactNode; error?: string; hint?: ReactNode; unit?: string; help?: string; children: ReactNode; className?: string }) => (
  <label className={cn('block', className)}>
    <span className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-fg/80">{label}{unit && <span className="font-normal text-muted">({unit})</span>}{help && <Tip text={help}><Info className="h-3.5 w-3.5 text-muted" /></Tip>}</span>
    {children}
    {error ? <span role="alert" className="mt-1 block text-xs text-alert">{error}</span> : hint ? <span className="mt-1 block text-xs text-muted">{hint}</span> : null}
  </label>
)

/* ───────── feedback ───────── */
export const Skeleton = ({ className }: { className?: string }) => <div className={cn('skeleton h-4 w-full', className)} aria-hidden />
export const Spinner = ({ className }: { className?: string }) => <Loader2 className={cn('h-5 w-5 animate-spin text-brand', className)} />
export const EmptyState = ({ title, body, action, icon }: { title: string; body?: ReactNode; action?: ReactNode; icon?: ReactNode }) => (
  <div className="flex flex-col items-center gap-2 rounded-2xl border border-dashed border-line px-6 py-10 text-center">
    <div className="grid h-11 w-11 place-items-center rounded-2xl bg-soft text-muted">{icon ?? <Inbox className="h-5 w-5" />}</div>
    <p className="font-semibold">{title}</p>{body && <p className="max-w-md text-sm text-muted">{body}</p>}{action && <div className="mt-2">{action}</div>}
  </div>
)
export const ErrorState = ({ error, retry }: { error: unknown; retry?: () => void }) => (
  <div role="alert" className="flex items-start gap-3 rounded-2xl border border-alert/30 bg-alert/5 p-4 text-sm">
    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-alert" />
    <div className="flex-1"><p className="font-semibold text-alert">Something went wrong</p><p className="text-muted">{(error as Error)?.message ?? 'Unexpected error'}</p></div>
    {retry && <Button size="sm" variant="outline" onClick={retry}>Retry</Button>}
  </div>
)
export const Notice = ({ tone = 'info', title, children, className }: { tone?: 'info' | 'warn' | 'alert' | 'demo'; title?: string; children: ReactNode; className?: string }) => {
  const m = { info: ['border-brand/25 bg-brand/5', <Info className="h-4 w-4 text-brand" />], warn: ['border-warn/40 bg-warn/10', <AlertTriangle className="h-4 w-4 text-warn" />],
    alert: ['border-alert/30 bg-alert/5', <ShieldAlert className="h-4 w-4 text-alert" />], demo: ['border-[#7A5AF8]/30 bg-[#7A5AF8]/5', <Sparkles className="h-4 w-4 text-[#7A5AF8]" />] }[tone]
  return <div className={cn('flex items-start gap-3 rounded-xl border p-3 text-sm', m[0] as string, className)}><span className="mt-0.5">{m[1]}</span><div>{title && <p className="font-semibold">{title}</p>}<div className="text-fg/80 leading-relaxed">{children}</div></div></div>
}
export const Progress = ({ value, tone = 'brand', className }: { value: number; tone?: 'brand' | 'ok' | 'warn' | 'alert'; className?: string }) => (
  <div className={cn('h-2 w-full overflow-hidden rounded-full bg-soft', className)} role="progressbar" aria-valuenow={Math.round(value * 100)} aria-valuemin={0} aria-valuemax={100}>
    <div className={cn('h-full rounded-full transition-all duration-700', { brand: 'bg-brand', ok: 'bg-ok', warn: 'bg-warn', alert: 'bg-alert' }[tone])} style={{ width: `${Math.max(0, Math.min(1, value)) * 100}%` }} />
  </div>
)
export const Stat = ({ label, value, sub, tone, icon }: { label: string; value: ReactNode; sub?: ReactNode; tone?: string; icon?: ReactNode }) => (
  <div className="rounded-2xl border border-line bg-card p-4 shadow-card">
    <div className="flex items-center justify-between text-xs font-medium text-muted">{label}{icon}</div>
    <div className="mt-1.5 font-display text-2xl font-bold tracking-tight" style={tone ? { color: tone } : undefined}>{value}</div>
    {sub && <div className="mt-0.5 text-xs text-muted">{sub}</div>}
  </div>
)
export const PageHeader = ({ title, subtitle, actions, badge }: { title: string; subtitle?: ReactNode; actions?: ReactNode; badge?: ReactNode }) => (
  <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
    <div><div className="flex flex-wrap items-center gap-2"><h1 className="text-2xl font-bold sm:text-3xl">{title}</h1>{badge}</div>{subtitle && <p className="mt-1 max-w-3xl text-sm text-muted">{subtitle}</p>}</div>
    {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
  </div>
)

/* ───────── Radix wrappers ───────── */
export const Tabs = RTabs.Root
export const TabsList = ({ className, ...p }: RTabs.TabsListProps) => <RTabs.List className={cn('inline-flex flex-wrap gap-1 rounded-xl bg-soft p-1', className)} {...p} />
export const TabsTrigger = ({ className, ...p }: RTabs.TabsTriggerProps) => <RTabs.Trigger className={cn('rounded-lg px-3 py-1.5 text-sm font-medium text-muted transition data-[state=active]:bg-card data-[state=active]:text-fg data-[state=active]:shadow-sm hover:text-fg', className)} {...p} />
export const TabsContent = ({ className, ...p }: RTabs.TabsContentProps) => <RTabs.Content className={cn('mt-4 focus-visible:outline-none', className)} {...p} />

export const Tip = ({ text, children }: { text: ReactNode; children: ReactNode }) => (
  <RTooltip.Provider delayDuration={120}><RTooltip.Root><RTooltip.Trigger asChild><span tabIndex={0} className="inline-flex cursor-help">{children}</span></RTooltip.Trigger>
    <RTooltip.Portal><RTooltip.Content sideOffset={6} className="z-[100] max-w-xs rounded-lg bg-navy px-3 py-2 text-xs leading-relaxed text-white shadow-xl">{text}<RTooltip.Arrow className="fill-navy" /></RTooltip.Content></RTooltip.Portal>
  </RTooltip.Root></RTooltip.Provider>
)

export const Dialog = ({ open, onOpenChange, title, description, children, wide }: { open: boolean; onOpenChange: (o: boolean) => void; title: string; description?: string; children: ReactNode; wide?: boolean }) => (
  <RDialog.Root open={open} onOpenChange={onOpenChange}><RDialog.Portal>
    <RDialog.Overlay className="fixed inset-0 z-50 bg-navy/60 backdrop-blur-sm" />
    <RDialog.Content className={cn('fixed left-1/2 top-1/2 z-50 max-h-[88vh] w-[92vw] -translate-x-1/2 -translate-y-1/2 overflow-y-auto rounded-2xl border border-line bg-card p-6 shadow-2xl', wide ? 'max-w-3xl' : 'max-w-lg')}>
      <div className="mb-4 flex items-start justify-between gap-4"><div><RDialog.Title className="text-lg font-semibold">{title}</RDialog.Title>{description && <RDialog.Description className="mt-1 text-sm text-muted">{description}</RDialog.Description>}</div>
        <RDialog.Close className="rounded-lg p-1 text-muted hover:bg-soft" aria-label="Close"><X className="h-4 w-4" /></RDialog.Close></div>
      {children}
    </RDialog.Content></RDialog.Portal></RDialog.Root>
)

export const Menu = ({ trigger, children, align = 'end' }: { trigger: ReactNode; children: ReactNode; align?: 'start' | 'end' }) => (
  <RMenu.Root><RMenu.Trigger asChild>{trigger}</RMenu.Trigger><RMenu.Portal>
    <RMenu.Content align={align} sideOffset={8} className="z-[90] min-w-[220px] rounded-xl border border-line bg-card p-1.5 shadow-xl">{children}</RMenu.Content></RMenu.Portal></RMenu.Root>
)
export const MenuItem = ({ children, onSelect, danger }: { children: ReactNode; onSelect?: () => void; danger?: boolean }) => (
  <RMenu.Item onSelect={onSelect} className={cn('flex cursor-pointer items-center gap-2 rounded-lg px-3 py-2 text-sm outline-none data-[highlighted]:bg-soft', danger && 'text-alert')}>{children}</RMenu.Item>
)
export const MenuLabel = ({ children }: { children: ReactNode }) => <RMenu.Label className="px-3 py-1.5 text-[11px] font-semibold uppercase tracking-wide text-muted">{children}</RMenu.Label>
export const MenuSep = () => <RMenu.Separator className="my-1 h-px bg-line" />

export const Logo = ({ className, size = 32 }: { className?: string; size?: number }) => (
  <svg width={size} height={size} viewBox="0 0 64 64" className={className} aria-hidden>
    <defs><linearGradient id="lg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#3978F6" /><stop offset="1" stopColor="#69D4F2" /></linearGradient></defs>
    <rect width="64" height="64" rx="16" fill="#101828" /><circle cx="32" cy="32" r="19" fill="url(#lg)" /><path d="M24 22v20M40 22v20M24 32h16" stroke="#fff" strokeWidth="5" strokeLinecap="round" />
  </svg>
)
