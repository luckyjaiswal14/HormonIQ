import { useMutation, useQuery } from '@tanstack/react-query'
import { Activity, Check, ChevronLeft, ChevronRight, ClipboardList, FlaskConical, HeartPulse, Brain, ScanLine, Save, CloudUpload } from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { toast } from 'sonner'
import { PatientGate } from '@/components/common'
import { TrendChart } from '@/components/charts'
import { Badge, Button, Card, CardBody, CardHeader, ErrorState, Field, Input, Notice, PageHeader, Progress, Provenance, Select, Skeleton } from '@/components/ui'
import { api, ApiError } from '@/lib/api'
import { useHistory, useInvalidate } from '@/lib/queries'
import { cn, fmtDate, titleCase } from '@/lib/utils'

const STEPS = [['clinical', 'Clinical', HeartPulse], ['hormonal', 'Hormonal & biochemical', FlaskConical], ['lifestyle', 'Lifestyle & nutrition', Activity], ['psychological', 'Psychological', Brain], ['ultrasound', 'Ultrasound', ScanLine]] as const
const today = () => new Date().toISOString().slice(0, 10)

/** localStorage-backed draft with debounce = "autosave". */
function useDraft<T>(key: string, initial: T): [T, (v: T) => void, boolean, () => void] {
  const [val, setVal] = useState<T>(() => { try { const s = localStorage.getItem(key); return s ? { ...initial, ...JSON.parse(s) } : initial } catch { return initial } })
  const [saved, setSaved] = useState(false); const t = useRef<any>(null)
  const set = (v: T) => { setVal(v); setSaved(false); clearTimeout(t.current); t.current = setTimeout(() => { localStorage.setItem(key, JSON.stringify(v)); setSaved(true) }, 500) }
  return [val, set, saved, () => { localStorage.removeItem(key); setSaved(false) }]
}
const Autosave = ({ saved }: { saved: boolean }) => <span className="flex items-center gap-1 text-xs text-muted">{saved ? <><CloudUpload className="h-3.5 w-3.5 text-ok" />Draft autosaved on this device</> : 'Draft autosaves as you type'}</span>
const clean = (o: Record<string, any>) => Object.fromEntries(Object.entries(o).filter(([, v]) => v !== '' && v != null).map(([k, v]) => [k, typeof v === 'string' && v.trim() !== '' && !Number.isNaN(Number(v)) && !['cycle_regularity', 'measured_on', 'recorded_on', 'test_date', 'source', 'lab_name'].includes(k) ? Number(v) : v]))

function fieldErr(e: unknown): Record<string, string> {
  if (e instanceof ApiError && e.fields) return Object.fromEntries(e.fields.map((f) => [f.field.split('.').pop()!, f.message]))
  return {}
}

/* ───────── generic numeric form (clinical + lifestyle) ───────── */
function NumericStep({ pid, kind, spec, dateKey, extra, history }: { pid: string; kind: 'clinical' | 'lifestyle'; spec: any[]; dateKey: string; extra?: React.ReactNode; history: any[] }) {
  const inv = useInvalidate()
  const [d, setD, saved, clear] = useDraft<Record<string, any>>(`hq-draft-${pid}-${kind}`, { [dateKey]: today() })
  const [errs, setErrs] = useState<Record<string, string>>({})
  const local = useMemo(() => { const e: Record<string, string> = {}; spec.forEach((f) => { const v = d[f.key]; if (v === '' || v == null) return; const x = Number(v); if (Number.isNaN(x)) e[f.key] = 'Enter a number'; else if (x < f.min || x > f.max) e[f.key] = `Plausible range ${f.min}–${f.max} ${f.unit}` }); if (d.bp_systolic && d.bp_diastolic && Number(d.bp_diastolic) >= Number(d.bp_systolic)) e.bp_diastolic = 'Diastolic must be lower than systolic'; return e }, [d, spec])
  const m = useMutation({ mutationFn: () => api(`/health/${kind}`, { body: { patient_id: pid, ...clean(d) } }), onSuccess: () => { inv(); toast.success(`${titleCase(kind)} data saved`); clear(); setD({ [dateKey]: today() }); setErrs({}) }, onError: (e) => { setErrs(fieldErr(e)); toast.error('Not saved', { description: (e as Error).message }) } })
  const err = { ...errs, ...local }
  const anyVal = spec.some((f) => d[f.key] !== '' && d[f.key] != null) || d.cycle_regularity
  return (
    <div className="grid gap-6 lg:grid-cols-3">
      <Card className="lg:col-span-2"><CardHeader title={kind === 'clinical' ? 'Clinical attributes' : 'Lifestyle & nutrition'} action={<Provenance kind={kind === 'clinical' ? 'patient' : 'patient'} />} /><CardBody>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Date" error={err[dateKey]}><Input type="date" max={today()} value={d[dateKey] ?? ''} onChange={(e) => setD({ ...d, [dateKey]: e.target.value })} /></Field><div />
          {spec.map((f) => <Field key={f.key} label={f.label} unit={f.unit} help={f.help} error={err[f.key]}><Input type="number" step={f.step} min={f.min} max={f.max} inputMode="decimal" value={d[f.key] ?? ''} onChange={(e) => setD({ ...d, [f.key]: e.target.value })} aria-invalid={!!err[f.key]} /></Field>)}
          {extra && (extra as any)(d, setD)}
        </div>
        <div className="mt-6 flex flex-wrap items-center justify-between gap-3"><Autosave saved={saved} /><Button loading={m.isPending} disabled={!anyVal || Object.keys(local).length > 0} onClick={() => m.mutate()}><Save className="h-4 w-4" />Save {kind} data</Button></div>
      </CardBody></Card>
      <Card><CardHeader title="Input history" subtitle={`${history.length} saved record(s)`} /><CardBody className="max-h-[420px] space-y-2 overflow-y-auto">
        {history.length === 0 ? <p className="text-sm text-muted">Nothing saved yet.</p> : [...history].reverse().slice(0, 12).map((h) => <div key={h.id} className="rounded-xl border border-line p-2.5 text-xs"><p className="font-semibold">{fmtDate(h.date)} {h.synthetic && <Badge tone="warn">synthetic</Badge>}</p><p className="mt-1 text-muted">{spec.filter((f) => h[f.key] != null).slice(0, 5).map((f) => `${f.label.split(' ')[0]} ${h[f.key]}`).join(' · ')}{h.cycle_regularity ? ` · cycle ${h.cycle_regularity}` : ''}</p></div>)}</CardBody></Card>
      {kind === 'lifestyle' && history.length > 1 && <Card className="lg:col-span-3"><CardHeader title="Lifestyle trends" /><CardBody className="grid gap-6 md:grid-cols-3">{[['glycemic_load', 'Glycemic load'], ['activity_met_min', 'MET-min/week'], ['sleep_hours', 'Sleep (h)']].map(([k, l]) => <div key={k}><p className="mb-1 text-xs font-semibold">{l}</p><TrendChart height={170} series={[{ name: l, data: history.filter((h) => h[k] != null).map((h) => ({ date: h.date, value: h[k] })) }]} /></div>)}</CardBody></Card>}
    </div>
  )
}

/* ───────── hormonal ───────── */
function HormonalStep({ pid, spec, history }: { pid: string; spec: any; history: any[] }) {
  const inv = useInvalidate()
  const [d, setD, saved, clear] = useDraft<any>(`hq-draft-${pid}-hormonal`, { test_date: today(), source: 'laboratory_report', lab_name: '', rows: {} })
  const [errs, setErrs] = useState<string[]>([])
  const rows = d.rows ?? {}
  const setRow = (k: string, patch: any) => setD({ ...d, rows: { ...rows, [k]: { ...(rows[k] ?? { unit: spec.analytes[k].units[0] }), ...patch } } })
  const entries = Object.entries(rows).filter(([, r]: any) => r.value !== '' && r.value != null).map(([analyte, r]: any) => ({ analyte, value: Number(r.value), unit: r.unit ?? spec.analytes[analyte].units[0], ref_low: r.ref_low === '' || r.ref_low == null ? null : Number(r.ref_low), ref_high: r.ref_high === '' || r.ref_high == null ? null : Number(r.ref_high) }))
  const localErr: Record<string, string> = {}
  entries.forEach((e) => { const a = spec.analytes[e.analyte]; const factor = { 'ng/mL': 1 } as any; void factor; if (Number.isNaN(e.value)) localErr[e.analyte] = 'Enter a number'; if (e.ref_low != null && e.ref_high != null && e.ref_low >= e.ref_high) localErr[e.analyte] = 'Lab range: low must be below high'; void a })
  const m = useMutation({ mutationFn: () => api<any>('/health/hormonal', { body: { patient_id: pid, test_date: d.test_date, source: d.source, lab_name: d.lab_name || null, entries } }),
    onSuccess: (r) => { inv(); toast.success(`${r.saved} result(s) saved`, { description: r.derived?.length ? `Auto-computed: ${r.derived.map((x: any) => `${titleCase(x.analyte)} ${x.value}`).join(', ')}` : undefined }); clear(); setD({ test_date: today(), source: d.source, lab_name: '', rows: {} }); setErrs([]) },
    onError: (e: any) => { setErrs(e.fields?.map((f: any) => f.message) ?? [e.message]) } })
  const group = (title: string, keys: string[]) => (
    <div><p className="mb-2 mt-4 text-xs font-bold uppercase tracking-wide text-muted">{title}</p>
      <div className="overflow-x-auto"><table className="w-full min-w-[640px] text-sm"><thead><tr className="text-left text-[11px] text-muted"><th className="pb-1 font-medium">Test</th><th className="pb-1 font-medium">Value</th><th className="pb-1 font-medium">Unit</th><th className="pb-1 font-medium">Lab ref. low</th><th className="pb-1 font-medium">Lab ref. high</th></tr></thead>
        <tbody>{keys.map((k) => { const a = spec.analytes[k]; const r = rows[k] ?? {}; return (
          <tr key={k} className="border-t border-line/60"><td className="py-1.5 pr-2 text-xs font-medium" title={a.help}>{a.label}</td>
            <td className="pr-2"><Input aria-label={`${a.label} value`} type="number" step="any" className="h-9 w-24" value={r.value ?? ''} onChange={(e) => setRow(k, { value: e.target.value })} /></td>
            <td className="pr-2"><Select aria-label={`${a.label} unit`} className="h-9 w-28" value={r.unit ?? a.units[0]} onChange={(e) => setRow(k, { unit: e.target.value })}>{a.units.map((u: string) => <option key={u}>{u}</option>)}</Select></td>
            <td className="pr-2"><Input aria-label={`${a.label} reference low`} type="number" step="any" className="h-9 w-20" value={r.ref_low ?? ''} onChange={(e) => setRow(k, { ref_low: e.target.value })} /></td>
            <td><Input aria-label={`${a.label} reference high`} type="number" step="any" className="h-9 w-20" value={r.ref_high ?? ''} onChange={(e) => setRow(k, { ref_high: e.target.value })} />{localErr[k] && <p className="text-[11px] text-alert">{localErr[k]}</p>}</td></tr>) })}</tbody></table></div></div>)
  const byDate = useMemo(() => { const g: Record<string, any[]> = {}; history.filter((h) => !h.derived).forEach((h) => (g[h.date] ??= []).push(h)); return Object.entries(g).sort().reverse() }, [history])
  return (
    <div className="grid gap-6 lg:grid-cols-3">
      <Card className="lg:col-span-2"><CardHeader title="Hormonal & biochemical assays" subtitle="Enter only what you have. LH/FSH and HOMA-IR are calculated automatically when their inputs share a date." action={<Provenance kind="lab" />} /><CardBody>
        <Notice tone="info" className="mb-4">No universal thresholds are applied. To see in-range / out-of-range flags, enter the <b>reference range printed on your laboratory report</b>.</Notice>
        <div className="grid gap-4 sm:grid-cols-3"><Field label="Test date"><Input type="date" max={today()} value={d.test_date} onChange={(e) => setD({ ...d, test_date: e.target.value })} /></Field>
          <Field label="Source of measurement"><Select value={d.source} onChange={(e) => setD({ ...d, source: e.target.value })}>{spec.sources.map((s: string) => <option key={s} value={s}>{titleCase(s)}</option>)}</Select></Field>
          <Field label="Laboratory (optional)"><Input value={d.lab_name} onChange={(e) => setD({ ...d, lab_name: e.target.value })} maxLength={120} /></Field></div>
        {group('Core hormones & metabolic markers', spec.core)}{group('Lipid profile', spec.lipids)}
        {errs.length > 0 && <div role="alert" className="mt-4 rounded-xl border border-alert/30 bg-alert/5 p-3 text-sm text-alert">{errs.map((e, i) => <p key={i}>{e}</p>)}</div>}
        <div className="mt-6 flex flex-wrap items-center justify-between gap-3"><Autosave saved={saved} /><Button loading={m.isPending} disabled={!entries.length || Object.keys(localErr).length > 0} onClick={() => m.mutate()}><Save className="h-4 w-4" />Save {entries.length || ''} result(s)</Button></div>
      </CardBody></Card>
      <Card><CardHeader title="Assay history" subtitle={`${byDate.length} test date(s)`} /><CardBody className="max-h-[560px] space-y-2 overflow-y-auto">{byDate.length === 0 ? <p className="text-sm text-muted">Nothing saved yet.</p> : byDate.slice(0, 8).map(([date, rs]) => <div key={date} className="rounded-xl border border-line p-2.5 text-xs"><p className="font-semibold">{fmtDate(date)}</p><p className="mt-1 text-muted">{rs.map((r) => `${spec.analytes[r.analyte]?.label ?? r.analyte} ${r.value} ${r.unit}`).join(' · ')}</p></div>)}</CardBody></Card>
    </div>
  )
}

/* ───────── psychological ───────── */
function PsychStep({ pid, spec, history }: { pid: string; spec: any; history: any[] }) {
  const inv = useInvalidate(); const [inst, setInst] = useState('gad7'); const [ans, setAns] = useState<Record<string, (number | null)[]>>({}); const [total, setTotal] = useState(''); const [date, setDate] = useState(today()); const [res, setRes] = useState<any>(null)
  const s = spec.instruments[inst]; const cur = ans[inst] ?? Array(s.items.length).fill(null)
  const complete = s.mode === 'items' ? cur.every((x: any) => x != null) : total !== '' && +total >= 0 && +total <= s.max_total
  const m = useMutation({ mutationFn: () => api<any>('/health/psychological', { body: { patient_id: pid, assessed_on: date, instrument: inst, ...(s.mode === 'items' ? { responses: cur } : { total: +total }) } }), onSuccess: (r) => { inv(); setRes(r); setAns({ ...ans, [inst]: Array(s.items.length).fill(null) }); setTotal('') }, onError: (e: any) => toast.error('Not saved', { description: e.message }) })
  return (
    <div className="grid gap-6 lg:grid-cols-3">
      <Card className="lg:col-span-2"><CardHeader title="Psychological screening" subtitle="Supportive, non-diagnostic self-report questionnaires" action={<Provenance kind="patient" />} /><CardBody>
        <Notice tone="info" className="mb-4">{spec.note}</Notice>
        <div className="mb-4 flex flex-wrap gap-2">{Object.entries(spec.instruments).map(([k, v]: any) => <button key={k} onClick={() => { setInst(k); setRes(null) }} className={cn('rounded-xl border px-3 py-2 text-sm font-medium', inst === k ? 'border-brand bg-brand/10 text-brand' : 'border-line text-muted hover:bg-soft')}>{v.label.split(' (')[0]}</button>)}</div>
        <p className="mb-1 font-semibold">{s.label}</p><p className="mb-4 text-xs text-muted">{s.note} Source: {s.reference}.</p>
        <Field label="Date completed" className="mb-4 max-w-[200px]"><Input type="date" max={today()} value={date} onChange={(e) => setDate(e.target.value)} /></Field>
        {s.mode === 'items' ? <div className="space-y-3"><p className="text-sm">Over the last 2 weeks, how often have you been bothered by the following problems?</p>
          {s.items.map((it: string, i: number) => <fieldset key={i} className="rounded-xl border border-line p-3"><legend className="px-1 text-sm font-medium">{i + 1}. {it}</legend><div className="mt-1 grid gap-2 sm:grid-cols-4">{s.options.map((o: string, v: number) => <label key={v} className={cn('flex cursor-pointer items-center gap-2 rounded-lg border px-2.5 py-2 text-xs transition', cur[i] === v ? 'border-brand bg-brand/10 text-brand' : 'border-line hover:bg-soft')}><input type="radio" className="accent-brand" name={`${inst}-${i}`} checked={cur[i] === v} onChange={() => setAns({ ...ans, [inst]: cur.map((x: any, j: number) => (j === i ? v : x)) })} />{o}</label>)}</div></fieldset>)}</div>
          : <Field label="PSS-10 total score" unit="0–40" hint={s.note}><Input type="number" min={0} max={40} value={total} onChange={(e) => setTotal(e.target.value)} className="max-w-[160px]" /></Field>}
        {res && <Notice tone="demo" title={`Score ${res.total} — ${res.band} range`} className="mt-4">{res.message}</Notice>}
        <div className="mt-6 flex justify-end"><Button loading={m.isPending} disabled={!complete} onClick={() => m.mutate()}><Save className="h-4 w-4" />Save {inst.toUpperCase()}</Button></div>
      </CardBody></Card>
      <Card><CardHeader title="Score history" /><CardBody className="space-y-2">{history.length === 0 ? <p className="text-sm text-muted">Nothing saved yet.</p> : [...history].reverse().slice(0, 10).map((h) => <div key={h.id} className="flex items-center justify-between rounded-xl border border-line p-2.5 text-xs"><span><b>{h.instrument.toUpperCase()}</b> · {fmtDate(h.date)}</span><span>{h.total} <Badge>{h.band}</Badge></span></div>)}
        <p className="pt-2 text-[11px] text-muted">If you are struggling, please reach out to a healthcare professional or a local support service. You are not alone.</p></CardBody></Card>
    </div>
  )
}

function Body({ pid }: { pid: string }) {
  const [step, setStep] = useState(0)
  const spec = useQuery({ queryKey: ['health-spec'], queryFn: () => api<any>('/health/spec'), staleTime: Infinity }); const h = useHistory(pid)
  useEffect(() => { window.scrollTo({ top: 0 }) }, [step])
  if (spec.isError) return <ErrorState error={spec.error} retry={() => spec.refetch()} />
  if (spec.isLoading || h.isLoading || !spec.data) return <Skeleton className="h-96" />
  const comp = h.data.completeness
  return (
    <>
      <PageHeader title="Health data entry" subtitle="Five domains feed the risk model and Digital Twin. Each step saves independently to your record." />
      <Card className="mb-6 p-4"><ol className="grid gap-2 sm:grid-cols-5">{STEPS.map(([k, l, I], i) => { const v = comp.per_domain[k]; return (
        <li key={k}><button onClick={() => setStep(i)} className={cn('flex w-full items-center gap-3 rounded-xl border p-3 text-left transition', step === i ? 'border-brand bg-brand/5 shadow-glow' : 'border-line hover:bg-soft')} aria-current={step === i ? 'step' : undefined}>
          <span className={cn('grid h-8 w-8 shrink-0 place-items-center rounded-lg', v >= 0.99 ? 'bg-ok text-white' : 'bg-soft text-muted')}>{v >= 0.99 ? <Check className="h-4 w-4" /> : <I className="h-4 w-4" />}</span>
          <span className="min-w-0"><span className="block truncate text-xs font-semibold">{i + 1}. {l}</span><Progress value={v} className="mt-1.5 h-1.5" tone={v >= 0.99 ? 'ok' : 'brand'} /></span></button></li>) })}</ol></Card>
      {step === 0 && <NumericStep pid={pid} kind="clinical" spec={spec.data.clinical.fields} dateKey="measured_on" history={h.data.clinical}
        extra={((d: any, setD: any) => <Field label="Menstrual cycle regularity" help="Regular, irregular (cycles outside typical variation) or absent."><Select value={d.cycle_regularity ?? ''} onChange={(e) => setD({ ...d, cycle_regularity: e.target.value })}><option value="">Not recorded</option>{spec.data.clinical.cycle_options.map((o: string) => <option key={o} value={o}>{titleCase(o)}</option>)}</Select></Field>) as any} />}
      {step === 1 && <HormonalStep pid={pid} spec={spec.data.hormonal} history={h.data.hormonal} />}
      {step === 2 && <NumericStep pid={pid} kind="lifestyle" spec={spec.data.lifestyle.fields} dateKey="recorded_on" history={h.data.lifestyle} />}
      {step === 3 && <PsychStep pid={pid} spec={spec.data.psychological} history={h.data.psychological} />}
      {step === 4 && <Card><CardHeader title="Ultrasound imaging" icon={<ScanLine className="h-[18px] w-[18px]" />} /><CardBody className="space-y-3"><p className="text-sm text-muted">Ultrasound upload has its own workspace with drag-and-drop, preview, preprocessing, quality checks and analysis history.</p><Link to="/app/ultrasound"><Button>Open ultrasound workspace</Button></Link></CardBody></Card>}
      <div className="mt-6 flex justify-between"><Button variant="outline" disabled={step === 0} onClick={() => setStep(step - 1)}><ChevronLeft className="h-4 w-4" />Back</Button>
        {step < 4 ? <Button variant="outline" onClick={() => setStep(step + 1)}>Next: {STEPS[step + 1][1]}<ChevronRight className="h-4 w-4" /></Button> : <Link to="/app/risk"><Button>Go to risk assessment<ChevronRight className="h-4 w-4" /></Button></Link>}</div>
    </>
  )
}
export default function DataEntry() { return <PatientGate>{(pid) => <Body pid={pid} />}</PatientGate> }
