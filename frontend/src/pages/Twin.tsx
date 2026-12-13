import { useMutation } from '@tanstack/react-query'
import { AlertTriangle, Dna, FlaskConical, History, Play, SlidersHorizontal, Sparkles, Trash2 } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { toast } from 'sonner'
import { ChartCard, PatientGate } from '@/components/common'
import { TwinChart } from '@/components/charts'
import { Badge, Button, Card, CardBody, CardHeader, EmptyState, ErrorState, Field, Input, Notice, PageHeader, Provenance, Skeleton, Tabs, TabsContent, TabsList, TabsTrigger, Tip } from '@/components/ui'
import { api } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { useInvalidate, useTwin } from '@/lib/queries'
import { cn, fmtDate, fmtNum, SERIES, titleCase } from '@/lib/utils'

const VARS = ['insulin', 'homa_ir', 'bmi', 'testosterone', 'glucose', 'amh', 'lh', 'fsh', 'risk'] as const
const VLABEL: Record<string, string> = { insulin: 'Insulin', homa_ir: 'HOMA-IR', bmi: 'BMI', testosterone: 'Testosterone', glucose: 'Glucose', amh: 'AMH', lh: 'LH', fsh: 'FSH', risk: 'Risk index (re-scored)' }
const PRESETS: { label: string; v: any }[] = [
  { label: 'Research scenario: −30% glycemic load + more activity', v: { name: '30% lower glycemic load + more activity', glycemic_load_change_pct: -30, activity_delta_met_min: 1000, caloric_shift_kcal: 0 } },
  { label: 'Moderate calorie deficit (−300 kcal)', v: { name: 'Calorie deficit −300 kcal', caloric_shift_kcal: -300, glycemic_load_change_pct: 0, activity_delta_met_min: 0 } },
  { label: 'Activity only (+1500 MET-min/wk)', v: { name: 'Activity +1500 MET', activity_delta_met_min: 1500, glycemic_load_change_pct: 0, caloric_shift_kcal: 0 } },
  { label: 'Sleep improvement (7.5 h, 88%)', v: { name: 'Sleep improvement', sleep_hours: 7.5, sleep_efficiency: 88, glycemic_load_change_pct: 0, activity_delta_met_min: 0, caloric_shift_kcal: 0 } },
]

const sliceTraj = (t: any, h: number) => ({ ...t, months: t.months.slice(0, h + 1), series: Object.fromEntries(Object.entries(t.series).map(([k, s]: any) => [k, { ...s, mean: s.mean.slice(0, h + 1), lo: s.lo?.slice(0, h + 1), hi: s.hi?.slice(0, h + 1) }])) })
const asRisk = (t: any) => ({ ...t, series: { ...t.series, risk: { mean: t.risk_projection.values, lo: null, hi: null, unit: 'index', label: 'Risk index' } } })

function Body({ pid }: { pid: string }) {
  const { user } = useAuth(); const inv = useInvalidate(); const [sp, setSp] = useSearchParams(); const q = useTwin(pid)
  const [v, setV] = useState<(typeof VARS)[number]>('insulin'); const [horizon, setHorizon] = useState(6); const [sel, setSel] = useState<string[]>([]); const [bands, setBands] = useState(true)
  const [form, setForm] = useState<any>({ name: '30% lower glycemic load + more activity', caloric_shift_kcal: 0, glycemic_load_change_pct: -30, activity_delta_met_min: 1000, sleep_hours: '', sleep_efficiency: '', medication_adherence_pct: '', horizon_months: 6 })
  const ro = user?.role === 'research_admin'
  const init = useMutation({ mutationFn: () => api('/digital-twin/initialize', { body: { patient_id: pid } }), onSuccess: () => { inv(); toast.success('Digital Twin initialised from your latest saved data') }, onError: (e: any) => toast.error('Cannot initialise', { description: e.message }) })
  const sim = useMutation({ mutationFn: () => api<any>('/digital-twin/simulate', { body: { patient_id: pid, ...Object.fromEntries(Object.entries(form).filter(([, x]) => x !== '' && x != null).map(([k, x]) => [k, k === 'name' ? x : Number(x)])) } }),
    onSuccess: (s) => { inv(); setSel((p) => [...new Set([...p, s.id])]); setHorizon(s.horizon_months); toast.success('Simulation complete', { description: 'Labelled as a research-model projection.' }) }, onError: (e: any) => toast.error('Simulation failed', { description: e.message }) })
  const del = useMutation({ mutationFn: (id: string) => api(`/digital-twin/scenarios/${id}`, { method: 'DELETE' }), onSuccess: () => { inv(); toast.success('Scenario removed') } })
  const scenarios: any[] = q.data?.scenarios ?? []
  useEffect(() => { if (scenarios.length && sel.length === 0) setSel(scenarios.filter((s) => s.kind === 'baseline').slice(-1).concat(scenarios.filter((s) => s.kind !== 'baseline').slice(0, 2)).map((s) => s.id)) }, [scenarios.length]) // eslint-disable-line
  const chosen = useMemo(() => scenarios.filter((s) => sel.includes(s.id)).map((s, i) => { const t = sliceTraj(s.trajectory, Math.min(horizon, s.horizon_months)); return { id: s.id, name: s.name, kind: s.kind, trajectory: v === 'risk' ? asRisk(t) : t, color: s.kind === 'baseline' ? '#98A2B3' : SERIES[(i + 1) % SERIES.length] } }), [scenarios, sel, horizon, v])
  if (q.isLoading) return <Skeleton className="h-[600px]" />
  if (q.isError) return <ErrorState error={q.error} retry={() => q.refetch()} />
  const d = q.data
  if (!d.initialized) return (<><PageHeader title="Digital Hormonal Twin" subtitle="A dynamic computational representation of your hormonal and metabolic state." />
    <Card className="mx-auto max-w-2xl"><CardBody className="space-y-4 text-center"><div className="mx-auto grid h-14 w-14 place-items-center rounded-2xl bg-brand/10 text-brand"><Dna className="h-7 w-7" /></div>
      <h2 className="text-xl font-bold">{d.can_initialize ? 'Ready to initialise' : 'More data needed'}</h2>
      {d.can_initialize ? <p className="text-sm text-muted">Your saved AMH, LH, FSH, testosterone, glucose, insulin and BMI form the 8-D starting state S₀.</p> : <><p className="text-sm text-muted">The twin is built only from real saved values — nothing is estimated for you. Still missing:</p><div className="flex flex-wrap justify-center gap-2">{d.missing.map((m: string) => <Badge key={m} tone="warn">{m}</Badge>)}</div></>}
      {!ro && <Button size="lg" disabled={!d.can_initialize} loading={init.isPending} onClick={() => init.mutate()}><Sparkles className="h-4 w-4" />Initialise Digital Twin</Button>}</CardBody></Card></>)
  const base = scenarios.find((s) => s.kind === 'baseline')
  const endTable = chosen.map((c) => c)
  return (
    <>
      <PageHeader title="Digital Hormonal Twin" badge={d.is_synthetic && <Badge tone="synthetic">Synthetic</Badge>} subtitle={<>State vector S<sub>t</sub> ∈ ℝ⁸ · control vector U<sub>t</sub> ∈ ℝ⁵ · engine <b>{d.engine}</b> · initialised {fmtDate(d.created_at)}</>}
        actions={!ro && <Button variant="outline" loading={init.isPending} onClick={() => init.mutate()}><Dna className="h-4 w-4" />Re-initialise from latest data</Button>} />
      <Notice tone="warn" className="mb-6" title="Research-model projections">{d.label} Shaded bands are an <i>assumed</i> uncertainty envelope. No medication changes are recommended or modelled as advice.</Notice>

      <div className="mb-6 grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-8">{Object.keys(d.state).map((k) => (
        <Tip key={k} text={<>Source: {d.state_sources[k]?.domain}{d.state_sources[k]?.date ? ` · ${fmtDate(d.state_sources[k].date)}` : ''}<br />Entered as: {d.state_sources[k]?.original}</>}>
          <div className="w-full rounded-2xl border border-line bg-card p-3 shadow-card"><p className="text-[11px] text-muted">{d.state_labels[k]}</p><p className="font-display text-xl font-bold">{fmtNum(d.state[k], 2)}</p><p className="text-[10px] text-muted">{d.state_units[k]}</p></div></Tip>))}</div>

      <Tabs defaultValue={sp.get('tab') === 'whatif' ? 'whatif' : 'forecast'} onValueChange={(t) => setSp({ tab: t })}>
        <TabsList><TabsTrigger value="forecast">Forecast & comparison</TabsTrigger><TabsTrigger value="whatif">What-if simulation</TabsTrigger><TabsTrigger value="history">Scenario history</TabsTrigger><TabsTrigger value="model">Assumptions & limits</TabsTrigger></TabsList>

        <TabsContent value="forecast"><div className="grid gap-6 xl:grid-cols-[1fr_320px]">
          <ChartCard title={`${VLABEL[v]} · ${horizon}-month projection`} subtitle="Current state vs simulated state" icon={<Dna className="h-[18px] w-[18px]" />} action={<Provenance kind="sim" />}
            csv={chosen.flatMap((c) => c.trajectory.months.map((m: number) => ({ scenario: c.name, month: m, value: c.trajectory.series[v]?.mean[m], low: c.trajectory.series[v]?.lo?.[m] ?? '', high: c.trajectory.series[v]?.hi?.[m] ?? '' })))} csvName={`twin-${v}.csv`}>
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2"><div className="flex flex-wrap gap-1">{VARS.map((k) => <button key={k} onClick={() => setV(k)} className={cn('rounded-lg px-2.5 py-1 text-xs font-medium', v === k ? 'bg-brand text-white' : 'bg-soft text-muted hover:text-fg')}>{VLABEL[k]}</button>)}</div>
              <div className="flex items-center gap-3"><div className="flex rounded-lg bg-soft p-0.5">{[1, 3, 6].map((h) => <button key={h} onClick={() => setHorizon(h)} aria-pressed={horizon === h} className={cn('rounded-md px-2.5 py-1 text-xs font-semibold', horizon === h ? 'bg-card shadow-sm' : 'text-muted')}>{h} mo</button>)}</div><label className="flex items-center gap-1.5 text-xs text-muted"><input type="checkbox" className="accent-brand" checked={bands} onChange={(e) => setBands(e.target.checked)} />Uncertainty band</label></div></div>
            {chosen.length ? <TwinChart scenarios={chosen} k={v} unit={v === 'risk' ? '' : d.state_units[v]} showBands={bands && v !== 'risk'} height={340} history={d.history[v]} /> : <EmptyState title="Select at least one scenario" />}
            {v === 'risk' && <p className="mt-2 text-xs text-muted">{scenarios[0]?.trajectory.risk_projection.note}</p>}
            {d.history[v]?.length > 0 && v !== 'risk' && <p className="mt-2 text-xs text-muted">Historical (saved) values: {d.history[v].slice(-6).map((h: any) => `${h.date.slice(5)}: ${h.value}`).join(' · ')}</p>}
          </ChartCard>
          <Card><CardHeader title="Scenarios shown" subtitle="Tick to compare" /><CardBody className="space-y-2">{scenarios.map((s, i) => <label key={s.id} className="flex cursor-pointer items-start gap-2.5 rounded-xl border border-line p-2.5 text-sm hover:bg-soft"><input type="checkbox" className="mt-1 accent-brand" checked={sel.includes(s.id)} onChange={() => setSel((p) => (p.includes(s.id) ? p.filter((x) => x !== s.id) : [...p, s.id]))} />
            <span className="min-w-0 flex-1"><span className="block font-medium leading-tight">{s.name}</span><span className="text-[11px] text-muted">{s.kind === 'baseline' ? 'baseline · current habits' : `${s.horizon_months}-month`}</span></span><span className="mt-1.5 h-3 w-3 rounded-full" style={{ background: s.kind === 'baseline' ? '#98A2B3' : SERIES[(chosen.findIndex((c) => c.id === s.id) + 1 || i + 1) % SERIES.length] }} /></label>)}</CardBody></Card>
        </div>
          <Card className="mt-6"><CardHeader title="Scenario comparison" subtitle={`Projected change at month ${horizon} relative to the current measured state; difference vs baseline`} /><CardBody className="overflow-x-auto"><table className="w-full min-w-[640px] text-sm"><thead><tr className="text-left text-xs text-muted"><th className="pb-2">Scenario</th>{['insulin', 'homa_ir', 'bmi', 'testosterone', 'glucose'].map((k) => <th key={k}>{VLABEL[k]}</th>)}</tr></thead>
            <tbody>{endTable.map((c) => <tr key={c.id} className="border-t border-line"><td className="py-2 font-medium"><span className="mr-2 inline-block h-2.5 w-2.5 rounded-full" style={{ background: c.color }} />{c.name}</td>{['insulin', 'homa_ir', 'bmi', 'testosterone', 'glucose'].map((k) => { const m = c.trajectory.series[k].mean; const e = m[Math.min(horizon, m.length - 1)]; const pctc = (e / m[0] - 1) * 100; const bm = base?.trajectory.series[k].mean; const dd = bm && c.kind !== 'baseline' ? e - bm[Math.min(horizon, bm.length - 1)] : null
              return <td key={k}><b>{fmtNum(e, 2)}</b> <span className={pctc < -0.05 ? 'text-ok' : pctc > 0.05 ? 'text-alert' : 'text-muted'}>({pctc > 0 ? '+' : ''}{pctc.toFixed(1)}%)</span>{dd != null && <span className="block text-[11px] text-muted">Δ vs baseline {dd > 0 ? '+' : ''}{dd.toFixed(2)}</span>}</td> })}</tr>)}</tbody></table></CardBody></Card>
        </TabsContent>

        <TabsContent value="whatif"><div className="grid gap-6 lg:grid-cols-[420px_1fr]">
          <Card><CardHeader title="Lifestyle intervention controls" subtitle="Changes relative to current habits" icon={<SlidersHorizontal className="h-[18px] w-[18px]" />} /><CardBody className="space-y-5">
            <div className="flex flex-wrap gap-1.5">{PRESETS.map((p) => <button key={p.label} onClick={() => setForm({ ...form, caloric_shift_kcal: 0, glycemic_load_change_pct: 0, activity_delta_met_min: 0, sleep_hours: '', sleep_efficiency: '', ...p.v })} className="rounded-lg border border-line px-2.5 py-1.5 text-left text-[11px] font-medium hover:border-brand hover:bg-brand/5">{p.label}</button>)}</div>
            <Field label="Scenario name"><Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} maxLength={120} /></Field>
            {[['glycemic_load_change_pct', 'Glycemic load change', '%', -60, 60, 5, d.control.glycemic_load ? `baseline ${d.control.glycemic_load} GL/day` : 'no baseline recorded'], ['caloric_shift_kcal', 'Daily caloric shift', 'kcal/day', -1000, 500, 50, d.control.caloric_intake ? `baseline ${d.control.caloric_intake} kcal` : ''], ['activity_delta_met_min', 'Physical activity change', 'MET-min/wk', -1000, 4000, 100, d.control.activity_met_min != null ? `baseline ${d.control.activity_met_min}` : '']].map(([k, l, u, mn, mx, st, hint]: any) => (
              <label key={k} className="block"><span className="flex justify-between text-xs font-semibold">{l}<span className="text-brand">{form[k] > 0 && k !== 'glycemic_load_change_pct' ? '+' : ''}{form[k]} {u}</span></span><input type="range" min={mn} max={mx} step={st} value={form[k]} onChange={(e) => setForm({ ...form, [k]: +e.target.value })} className="mt-1.5 w-full accent-brand" /><span className="text-[11px] text-muted">{hint}</span></label>))}
            <div className="grid grid-cols-2 gap-3"><Field label="Sleep duration target" unit="h" hint={d.control.sleep_hours ? `baseline ${d.control.sleep_hours}` : 'no baseline: ignored'}><Input type="number" step="0.1" min={3} max={12} value={form.sleep_hours} onChange={(e) => setForm({ ...form, sleep_hours: e.target.value })} /></Field>
              <Field label="Sleep quality target" unit="% efficiency" hint={d.control.sleep_efficiency ? `baseline ${d.control.sleep_efficiency}` : ''}><Input type="number" min={40} max={100} value={form.sleep_efficiency} onChange={(e) => setForm({ ...form, sleep_efficiency: e.target.value })} /></Field></div>
            <Field label="Medication adherence target" unit="% of doses" help="Only applies if you have a prescribed therapy on record. This tool never advises starting, stopping or changing medication." hint={d.control.medication_adherence != null ? `baseline ${d.control.medication_adherence}%` : 'No prescribed therapy on record: ignored'}><Input type="number" min={0} max={100} disabled={d.control.medication_adherence == null} value={form.medication_adherence_pct} onChange={(e) => setForm({ ...form, medication_adherence_pct: e.target.value })} /></Field>
            <Field label="Horizon"><div className="flex gap-2">{[1, 3, 6].map((h) => <button key={h} onClick={() => setForm({ ...form, horizon_months: h })} className={cn('flex-1 rounded-xl border py-2 text-sm font-semibold', form.horizon_months === h ? 'border-brand bg-brand/10 text-brand' : 'border-line text-muted')}>{h} month{h > 1 && 's'}</button>)}</div></Field>
            {!ro ? <Button className="w-full" size="lg" loading={sim.isPending} onClick={() => sim.mutate()}><Play className="h-4 w-4" />Run simulation</Button> : <Notice tone="info">Read-only access.</Notice>}
          </CardBody></Card>
          <div className="space-y-6">{sim.data ? <Card><CardHeader title={`Result: ${sim.data.name}`} subtitle="Saved to scenario history" icon={<FlaskConical className="h-[18px] w-[18px]" />} action={<Provenance kind="sim" />} /><CardBody className="space-y-4">
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">{['insulin', 'homa_ir', 'bmi', 'testosterone'].map((k) => { const s = sim.data.summary[k]; return <div key={k} className="rounded-xl bg-soft p-3"><p className="text-[11px] text-muted">{VLABEL[k]} @ {sim.data.horizon_months} mo</p><p className="font-display text-xl font-bold">{fmtNum(s.end, 2)}</p><p className={cn('text-xs font-semibold', s.pct < 0 ? 'text-ok' : s.pct > 0 ? 'text-alert' : 'text-muted')}>{s.pct > 0 ? '+' : ''}{s.pct}%{s.vs_baseline_delta != null && <span className="block font-normal text-muted">vs baseline {s.vs_baseline_delta > 0 ? '+' : ''}{s.vs_baseline_delta.toFixed(2)}</span>}</p></div> })}</div>
            <TwinChart scenarios={[...(base ? [{ id: base.id, name: base.name, kind: 'baseline', trajectory: sliceTraj(base.trajectory, sim.data.horizon_months), color: '#98A2B3' }] : []), { id: sim.data.id, name: sim.data.name, kind: 'intervention', trajectory: sim.data.trajectory, color: '#3978F6' }]} k="homa_ir" unit="" height={260} />
            <p className="text-xs text-muted">Showing HOMA-IR. Open <b>Forecast & comparison</b> for all variables, bands and multi-scenario overlays.</p></CardBody></Card> : <EmptyState title="Run a scenario to see projections" icon={<SlidersHorizontal className="h-5 w-5" />} body="Pick a preset or move the sliders. Baseline = your current habits continued." />}
            <Notice tone="warn" title="Assumptions used">{(sim.data?.trajectory?.assumptions ?? d.assumptions).slice(0, 5).map((a: string, i: number) => <p key={i} className="text-xs">• {a}</p>)}</Notice></div>
        </div></TabsContent>

        <TabsContent value="history"><Card><CardHeader title="Scenario history" icon={<History className="h-[18px] w-[18px]" />} subtitle={`${scenarios.length} scenario(s) for the current twin state${d.stale_scenarios ? ` · ${d.stale_scenarios} from earlier twin states hidden` : ''}`} /><CardBody className="space-y-2">
          {scenarios.map((s) => <div key={s.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line p-3 text-sm"><div><p className="font-semibold">{s.name} <Badge tone={s.kind === 'baseline' ? 'neutral' : 'brand'}>{s.kind}</Badge></p><p className="text-xs text-muted">{fmtDate(s.created_at)} · {s.horizon_months} months · GL {s.parameters.glycemic_load_change_pct}% · kcal {s.parameters.caloric_shift_kcal} · activity {s.parameters.activity_delta_met_min >= 0 ? '+' : ''}{s.parameters.activity_delta_met_min} MET · engine {s.engine}</p></div>
            {s.kind !== 'baseline' && !ro && <Button size="icon" variant="ghost" aria-label={`Delete ${s.name}`} onClick={() => del.mutate(s.id)}><Trash2 className="h-4 w-4" /></Button>}</div>)}</CardBody></Card></TabsContent>

        <TabsContent value="model"><div className="grid gap-6 md:grid-cols-2">
          <Card><CardHeader title="State transition model" icon={<Dna className="h-[18px] w-[18px]" />} /><CardBody className="space-y-3 text-sm text-muted"><p className="rounded-xl bg-soft p-3 font-mono text-xs text-fg">S<sub>t+1</sub> = f(S<sub>t</sub>, U<sub>t</sub>, z<sub>fused</sub>; θ<sub>twin</sub>) + ε<sub>t</sub></p><p><b className="text-fg">S<sub>t</sub></b> = [AMH, LH, FSH, Testosterone, Glucose, Insulin, HOMA-IR, BMI]</p><p><b className="text-fg">U<sub>t</sub></b> = [Caloric shift, Glycemic load, Physical activity, Sleep index, Medication adherence]</p><p>The preferred forecaster is a GRU (<code>GRUTwinNet</code>, implemented); with no trained checkpoint the deterministic baseline engine above is used. ε is represented as a deterministic assumed envelope — never as random draws presented as biology.</p></CardBody></Card>
          <Card><CardHeader title="Assumptions & limitations" icon={<AlertTriangle className="h-[18px] w-[18px] text-warn" />} /><CardBody><ul className="space-y-2 text-xs text-muted">{d.assumptions.map((a: string, i: number) => <li key={i}>• {a}</li>)}<li>• Coefficients link lifestyle changes to biomarkers through illustrative literature-direction effects; they are not fitted to this person and ignore genetics, medication, illness and measurement error.</li><li>• Inputs are the latest saved values; stale or missing data directly limit the projection.</li></ul></CardBody></Card></div></TabsContent>
      </Tabs>
    </>
  )
}
export default function Twin() { return <PatientGate>{(pid) => <Body pid={pid} />}</PatientGate> }
