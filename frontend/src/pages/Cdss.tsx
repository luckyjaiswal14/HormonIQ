import { useMutation, useQuery } from '@tanstack/react-query'
import { Activity, AlertTriangle, ClipboardCheck, Dna, FileText, GitCompare, History, MessageSquarePlus, ScanLine, Stethoscope } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { toast } from 'sonner'
import { ApiImage, ChartCard, DemoEstimateNote, PatientGate, RiskGauge } from '@/components/common'
import { HBars, TrendChart, TwinChart } from '@/components/charts'
import { Badge, Button, Card, CardBody, CardHeader, EmptyState, ErrorState, Notice, PageHeader, Progress, Provenance, Skeleton, SyntheticBadge, Tabs, TabsContent, TabsList, TabsTrigger, Textarea } from '@/components/ui'
import { api } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { usePatient } from '@/lib/patient'
import { useAnalytics, useGenerateReport, useInvalidate, useRiskHistory, useRunRisk, useScans, useSummary, useTwin } from '@/lib/queries'
import { fmtDate, fmtNum, pct, RISK_LABEL, riskColor, SERIES, titleCase } from '@/lib/utils'

function Section({ title, kind, icon, children, className }: { title: string; kind: any; icon?: React.ReactNode; children: React.ReactNode; className?: string }) {
  return <Card className={className}><CardHeader title={title} icon={icon} action={<Provenance kind={kind} />} /><CardBody>{children}</CardBody></Card>
}
const KV = ({ rows }: { rows: [string, any, string?][] }) => <dl className="grid gap-x-6 gap-y-2 sm:grid-cols-2">{rows.map(([k, v, s]) => <div key={k} className="flex justify-between border-b border-line/60 pb-1.5 text-sm"><dt className="text-muted">{k}</dt><dd className="font-medium">{v ?? '—'}{s && <span className="ml-1 text-[11px] font-normal text-muted">{s}</span>}</dd></div>)}</dl>

function Notes({ pid, assessmentId }: { pid: string; assessmentId?: string }) {
  const inv = useInvalidate(); const [body, setBody] = useState('')
  const q = useQuery({ queryKey: ['notes', pid], queryFn: () => api<any[]>(`/patients/${pid}/notes`) })
  const add = useMutation({ mutationFn: () => api(`/patients/${pid}/notes`, { body: { body, linked_assessment_id: assessmentId } }), onSuccess: () => { inv(); setBody(''); toast.success('Note added') }, onError: (e: any) => toast.error(e.message) })
  return <Section title="Clinician observations" kind="clin" icon={<MessageSquarePlus className="h-[18px] w-[18px]" />}>
    <div className="space-y-3"><Textarea aria-label="New clinician note" placeholder="Add an observation, interpretation or follow-up plan…" value={body} onChange={(e) => setBody(e.target.value)} maxLength={5000} /><div className="flex justify-end"><Button size="sm" disabled={!body.trim()} loading={add.isPending} onClick={() => add.mutate()}>Add note</Button></div></div>
    <div className="mt-4 space-y-3">{q.isLoading ? <Skeleton className="h-16" /> : q.data?.length ? q.data.map((n) => <div key={n.id} className="rounded-xl border border-line p-3 text-sm"><p className="text-xs text-muted">{n.author} · {fmtDate(n.created_at)}</p><p className="mt-1 whitespace-pre-wrap">{n.body}</p></div>) : <p className="text-sm text-muted">No notes yet.</p>}</div></Section>
}

function Compare({ pid }: { pid: string }) {
  const h = useRiskHistory(pid); const [a, setA] = useState(''); const [b, setB] = useState('')
  useEffect(() => { if (h.data && h.data.length >= 2 && !a) { setA(h.data[1].id); setB(h.data[0].id) } }, [h.data]) // eslint-disable-line
  if (!h.data || h.data.length < 2) return <EmptyState title="Need two assessments to compare" body="Run another assessment after updating data to compare longitudinally." />
  const A = h.data.find((x) => x.id === a), B = h.data.find((x) => x.id === b)
  const keys = [...new Set([...Object.keys(A?.features_used ?? {}), ...Object.keys(B?.features_used ?? {})])]
  const sel = (v: string, set: (s: string) => void, l: string) => <label className="text-xs font-semibold">{l}<select value={v} onChange={(e) => set(e.target.value)} className="ml-2 h-9 rounded-xl border border-line bg-card px-2 text-sm font-normal">{h.data!.map((x) => <option key={x.id} value={x.id}>{fmtDate(x.created_at)} · {fmtNum(x.score, 2)}</option>)}</select></label>
  return <Card><CardHeader title="Compare longitudinal assessments" icon={<GitCompare className="h-[18px] w-[18px]" />} action={<Provenance kind="model" />} /><CardBody className="space-y-4"><div className="flex flex-wrap gap-4">{sel(a, setA, 'Earlier')}{sel(b, setB, 'Later')}</div>
    {A && B && <><div className="grid grid-cols-3 gap-3 text-center"><div className="rounded-xl bg-soft p-3"><p className="text-xs text-muted">Earlier</p><p className="font-display text-2xl font-bold">{fmtNum(A.score, 2)}</p></div><div className="rounded-xl bg-soft p-3"><p className="text-xs text-muted">Change</p><p className="font-display text-2xl font-bold" style={{ color: B.score - A.score > 0 ? '#E76F7A' : '#16A394' }}>{B.score - A.score > 0 ? '+' : ''}{fmtNum(B.score - A.score, 3)}</p></div><div className="rounded-xl bg-soft p-3"><p className="text-xs text-muted">Later</p><p className="font-display text-2xl font-bold">{fmtNum(B.score, 2)}</p></div></div>
      <table className="w-full text-sm"><thead><tr className="text-left text-xs text-muted"><th className="pb-2">Input</th><th>Earlier</th><th>Later</th><th>Change</th></tr></thead><tbody>{keys.map((k) => { const x = A.features_used[k], y = B.features_used[k]; const lab = B.contributions.find((c: any) => c.feature === k)?.label ?? A.contributions.find((c: any) => c.feature === k)?.label ?? titleCase(k); return <tr key={k} className="border-t border-line"><td className="py-1.5">{lab}</td><td>{x != null ? fmtNum(x, 2) : <span className="text-muted">missing</span>}</td><td>{y != null ? fmtNum(y, 2) : <span className="text-muted">missing</span>}</td><td className="text-xs">{x != null && y != null ? `${y - x > 0 ? '+' : ''}${fmtNum(y - x, 2)}` : '—'}</td></tr> })}</tbody></table></>}</CardBody></Card>
}

function Body({ pid }: { pid: string }) {
  const { user } = useAuth(); const s = useSummary(pid); const risks = useRiskHistory(pid); const twin = useTwin(pid); const scans = useScans(pid); const an = useAnalytics(pid)
  const tl = useQuery({ queryKey: ['timeline', pid], queryFn: () => api<any[]>(`/patients/${pid}/timeline`) })
  const run = useRunRisk(pid); const rep = useGenerateReport(pid)
  const reps = useQuery({ queryKey: ['reports', pid], queryFn: () => api<any[]>(`/reports?patient_id=${pid}`), enabled: user?.role !== 'research_admin' })
  const { current } = usePatient()
  const scen = useMemo(() => (twin.data?.scenarios ?? []).slice(0, 3).map((x: any, i: number) => ({ ...x, color: x.kind === 'baseline' ? '#98A2B3' : SERIES[i % SERIES.length] })), [twin.data])
  if (s.isLoading) return <Skeleton className="h-[600px]" />
  if (s.isError) return <ErrorState error={s.error} retry={() => s.refetch()} />
  const d = s.data; const p = d.profile; const snap = d.snapshot; const r = d.latest_risk; const comp = d.completeness; const clin = user?.role === 'clinician'
  const prompts: string[] = []
  if (r?.output_kind === 'demo_estimate') prompts.push('The risk value is a DEMONSTRATION estimate; do not use it for clinical decisions.')
  Object.entries(snap.hormonal).forEach(([k, v]: any) => { if ((v.ref_low != null && v.value < v.ref_low) || (v.ref_high != null && v.value > v.ref_high)) prompts.push(`${titleCase(k)} ${v.value} ${v.unit} is outside the laboratory range entered (${v.ref_low ?? '–'}–${v.ref_high ?? '–'}).`) })
  Object.entries(comp.missing).forEach(([k, m]: any) => { if (m.length) prompts.push(`Missing ${k} data: ${m.slice(0, 5).map(titleCase).join(', ')}${m.length > 5 ? '…' : ''}.`) })
  Object.entries(snap.psychological).forEach(([k, v]: any) => { if (['moderate', 'moderately severe', 'severe', 'high'].includes(v.band)) prompts.push(`${k.toUpperCase()} screening score ${v.value} (${v.band} range) — consider supportive follow-up.`) })
  if (r && r.completeness < 0.6) prompts.push(`Model input completeness is only ${pct(r.completeness)}; interpret the estimate cautiously.`)
  if (!snap.ultrasound) prompts.push('No ultrasound on file; polycystic ovarian morphology cannot be considered.')
  return (
    <>
      <PageHeader title="Clinical decision support" badge={p.is_synthetic && <SyntheticBadge />} subtitle={<><b>{p.full_name}</b> <span className="text-muted">({p.pseudonym})</span>{p.deidentified && ' · de-identified view'} · Outputs are decision <i>support</i> and never replace clinical judgment.</>}
        actions={clin && <><Button variant="outline" loading={run.isPending} onClick={() => run.mutate()}><Activity className="h-4 w-4" />Run assessment</Button><Button loading={rep.isPending} onClick={() => rep.mutate()}><FileText className="h-4 w-4" />Export report</Button></>} />
      <Notice tone="warn" className="mb-6" title="Review model limitations">This platform does not diagnose PCOS and does not replace a gynaecologist or endocrinologist. Patient-provided data, laboratory/imaging data, model-derived predictions, simulated projections and clinician observations are kept in separate panels below.</Notice>
      <Tabs defaultValue="overview"><TabsList><TabsTrigger value="overview">Overview</TabsTrigger><TabsTrigger value="data">Patient & lab data</TabsTrigger><TabsTrigger value="model">Model & XAI</TabsTrigger><TabsTrigger value="sim">Projections</TabsTrigger><TabsTrigger value="long">Longitudinal</TabsTrigger>{!p.deidentified && <TabsTrigger value="notes">Notes & timeline</TabsTrigger>}</TabsList>

        <TabsContent value="overview"><div className="grid gap-6 lg:grid-cols-3">
          <Section title="Risk assessment overview" kind="model" icon={<Activity className="h-[18px] w-[18px]" />}>{r ? <div className="flex flex-col items-center text-center"><RiskGauge score={r.score} low={r.score_low} high={r.score_high} cls={r.risk_class} /><p className="text-sm font-semibold" style={{ color: riskColor(r.risk_class) }}>{RISK_LABEL[r.risk_class]} model-estimated association</p><p className="mt-1 text-xs text-muted">{fmtDate(r.created_at)} · completeness {pct(r.completeness)}</p><div className="mt-2"><DemoEstimateNote kind={r.output_kind} /></div></div> : <EmptyState title="No assessment" />}</Section>
          <Section title="Suggestions for clinician review" kind="model" icon={<ClipboardCheck className="h-[18px] w-[18px]" />} className="lg:col-span-2"><p className="mb-2 text-xs text-muted">Rule-based prompts generated from saved data — not diagnoses or treatment recommendations.</p><ul className="space-y-2">{prompts.length ? prompts.map((x, i) => <li key={i} className="flex gap-2 rounded-xl bg-soft px-3 py-2 text-sm"><AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-warn" />{x}</li>) : <li className="text-sm text-ok">No automatic prompts.</li>}</ul></Section>
          <Section title="Data completeness" kind="patient" className="lg:col-span-3"><div className="grid gap-4 sm:grid-cols-5">{Object.entries(comp.per_domain).map(([k, v]: any) => <div key={k}><p className="mb-1 text-xs capitalize text-muted">{k}</p><p className="font-display text-xl font-bold">{pct(v)}</p><Progress value={v} tone={v > 0.8 ? 'ok' : 'warn'} className="mt-1" /></div>)}</div></Section></div></TabsContent>

        <TabsContent value="data"><div className="grid gap-6 lg:grid-cols-2">
          <Section title="Clinical profile" kind="patient"><KV rows={[['Age', p.age, 'y'], ['BMI', fmtNum(p.bmi), 'kg/m²'], ['Waist-to-hip', fmtNum(p.waist_hip_ratio, 2)], ['Blood pressure', p.bp_systolic ? `${p.bp_systolic}/${p.bp_diastolic}` : null, 'mmHg'], ['Cycle', p.cycle_regularity], ['mFG', p.mfg_score], ['Diagnosis (clinician-documented)', titleCase(p.diagnosis_status)]]} />{!p.deidentified && p.medical_history && <p className="mt-3 text-xs text-muted">History: {p.medical_history}</p>}</Section>
          <Section title="Hormonal data summary" kind="lab" icon={<Activity className="h-[18px] w-[18px]" />}><div className="grid grid-cols-2 gap-2">{Object.entries(snap.hormonal).slice(0, 14).map(([k, v]: any) => { const out = (v.ref_low != null && v.value < v.ref_low) || (v.ref_high != null && v.value > v.ref_high); return <div key={k} className="rounded-xl bg-soft p-2.5 text-xs"><p className="text-muted">{titleCase(k)}</p><p className="font-semibold">{fmtNum(v.value, 2)} {v.unit} {out && <Badge tone="warn">outside lab range</Badge>}</p><p className="text-[10px] text-muted">{fmtDate(v.date)}</p></div> })}</div></Section>
          <Section title="Ultrasound analysis summary" kind="lab" icon={<ScanLine className="h-[18px] w-[18px]" />}>{scans.data?.[0] ? <div className="flex gap-4"><div className="h-32 w-32 shrink-0 overflow-hidden rounded-xl bg-black"><ApiImage path={`/ultrasound/${scans.data[0].id}/image`} alt="Latest scan" className="h-32 w-32" /></div><div className="text-sm"><p className="font-semibold">{fmtDate(scans.data[0].scan_date)}</p><p className="text-xs text-muted">Manual AFC L/R {scans.data[0].afc_left ?? '—'}/{scans.data[0].afc_right ?? '—'} · volume {scans.data[0].volume_left_ml ?? '—'}/{scans.data[0].volume_right_ml ?? '—'} mL</p>{scans.data[0].analysis && <p className="mt-1 text-xs">Quality: {scans.data[0].analysis.quality.status} · model: {titleCase(scans.data[0].analysis.model_status)}</p>}<Link to="/app/ultrasound" className="mt-2 inline-block text-xs font-semibold text-brand">Open workspace →</Link></div></div> : <EmptyState title="No ultrasound" />}</Section>
          <Section title="Lifestyle & psychological summary" kind="patient"><KV rows={[['Glycemic load', snap.lifestyle.glycemic_load?.value], ['Activity', snap.lifestyle.activity_met_min?.value, 'MET-min/wk'], ['Sleep', snap.lifestyle.sleep_hours?.value, 'h'], ['Fiber', snap.lifestyle.dietary_fiber?.value, 'g'], ...Object.entries(snap.psychological).map(([k, v]: any) => [k.toUpperCase(), `${v.value} (${v.band})`] as [string, any])]} /></Section></div></TabsContent>

        <TabsContent value="model"><div className="grid gap-6 lg:grid-cols-2">
          <ChartCard title="Contributing features" subtitle="Model-derived" icon={<Activity className="h-[18px] w-[18px]" />} action={<Provenance kind="model" />}>{r?.contributions?.length ? <HBars signed data={r.contributions.slice(0, 10).map((c: any) => ({ name: c.label.slice(0, 26), value: c.contribution }))} /> : <EmptyState title="No attribution available" />}<Link to="/app/xai" className="mt-3 inline-block text-xs font-semibold text-brand">Open full XAI (SHAP · LIME · Grad-CAM++) →</Link></ChartCard>
          <Section title="Model limitations" kind="model" icon={<AlertTriangle className="h-[18px] w-[18px]" />}><ul className="space-y-2 text-xs text-muted">{(r?.limitations ?? ['No assessment run yet.']).map((l: string, i: number) => <li key={i}>• {l}</li>)}</ul></Section></div></TabsContent>

        <TabsContent value="sim"><Section title="Digital Twin projections" kind="sim" icon={<Dna className="h-[18px] w-[18px]" />}>{twin.data?.initialized ? <div className="space-y-4"><div className="grid gap-6 md:grid-cols-2">{[['insulin', 'Insulin'], ['homa_ir', 'HOMA-IR']].map(([k, l]) => <div key={k}><p className="mb-1 text-xs font-semibold">{l}</p><TwinChart scenarios={scen} k={k} height={240} /></div>)}</div><Link to="/app/twin?tab=whatif"><Button variant="outline"><Dna className="h-4 w-4" />Open simulator</Button></Link><p className="text-xs text-muted">Research-model projections — not biological predictions.</p></div> : <EmptyState title="Twin not initialised" action={<Link to="/app/twin"><Button>Open Digital Twin</Button></Link>} />}</Section></TabsContent>

        <TabsContent value="long"><div className="space-y-6"><Compare pid={pid} /><ChartCard title="Biomarker history" subtitle="Saved laboratory values" icon={<History className="h-[18px] w-[18px]" />}>{an.data && Object.keys(an.data.biomarkers).length ? <TrendChart height={260} series={['fasting_insulin', 'homa_ir', 'amh'].filter((k) => an.data.biomarkers[k]).map((k) => ({ name: titleCase(k), data: an.data.biomarkers[k] }))} /> : <EmptyState title="No biomarker history" />}</ChartCard></div></TabsContent>

        {!p.deidentified && <TabsContent value="notes"><div className="grid gap-6 lg:grid-cols-2">{clin ? <Notes pid={pid} assessmentId={r?.id} /> : <EmptyState title="Notes are clinician-only" />}
          <Card><CardHeader title="Patient timeline" icon={<History className="h-[18px] w-[18px]" />} /><CardBody className="max-h-[520px] space-y-3 overflow-y-auto">{tl.isLoading ? <Skeleton className="h-32" /> : tl.data?.map((e) => <div key={e.type + e.id} className="flex gap-3 border-l-2 border-brand/40 pl-3 text-sm"><div><p className="font-medium">{e.title} {e.synthetic && <Badge tone="warn">synthetic</Badge>}</p><p className="text-xs text-muted">{fmtDate(e.date)} · {e.type}</p></div></div>)}</CardBody></Card>
          <Card className="lg:col-span-2"><CardHeader title="Generated reports" icon={<FileText className="h-[18px] w-[18px]" />} action={clin && <Button size="sm" loading={rep.isPending} onClick={() => rep.mutate()}>Generate & download</Button>} /><CardBody>{reps.data?.length ? <ul className="space-y-1 text-sm">{reps.data.map((x) => <li key={x.id} className="flex justify-between border-b border-line/60 py-1.5"><span>{x.title}</span><span className="text-xs text-muted">{fmtDate(x.created_at)}</span></li>)}</ul> : <p className="text-sm text-muted">No reports yet.</p>}</CardBody></Card></div></TabsContent>}
      </Tabs>
    </>
  )
}

export default function Cdss() {
  const { id } = useParams(); const { setPatientId, patientId } = usePatient()
  useEffect(() => { if (id && id !== patientId) setPatientId(id) }, [id, patientId, setPatientId])
  return <PatientGate>{(pid) => <Body pid={id ?? pid} />}</PatientGate>
}
