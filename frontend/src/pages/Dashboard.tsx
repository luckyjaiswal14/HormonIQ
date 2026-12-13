import { motion } from 'framer-motion'
import { Activity, ArrowRight, Brain, Calendar, CheckCircle2, Dna, FileText, Lightbulb, ScanLine, Sparkles, SlidersHorizontal, ClipboardPen, History } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { ApiImage, DemoEstimateNote, PatientGate, RiskGauge } from '@/components/common'
import { MiniArea, TrendChart } from '@/components/charts'
import { Badge, Button, Card, CardBody, CardHeader, EmptyState, ErrorState, PageHeader, Progress, Provenance, Skeleton, SyntheticBadge } from '@/components/ui'
import { useAuth } from '@/lib/auth'
import { useAnalytics, useGenerateReport, useRunRisk, useScans, useSummary } from '@/lib/queries'
import { fmtDate, fmtNum, pct, RISK_LABEL, riskColor, titleCase } from '@/lib/utils'

const toneMap: Record<string, any> = { info: 'brand', attention: 'warn', support: 'violet' }

function Body({ pid }: { pid: string }) {
  const { user } = useAuth(); const nav = useNavigate()
  const q = useSummary(pid); const an = useAnalytics(pid); const scans = useScans(pid)
  const run = useRunRisk(pid, () => nav('/app/risk')); const rep = useGenerateReport(pid)
  if (q.isLoading) return <div className="grid gap-4 lg:grid-cols-3">{Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-56 rounded-2xl" />)}</div>
  if (q.isError) return <ErrorState error={q.error} retry={() => q.refetch()} />
  const d = q.data; const p = d.profile; const comp = d.completeness; const r = d.latest_risk; const snap = d.snapshot
  const readonly = user?.role === 'research_admin'
  const scan = scans.data?.[0]
  const actions = [
    { label: 'Run New Risk Assessment', icon: Activity, onClick: () => run.mutate(), loading: run.isPending, disabled: readonly },
    { label: 'Upload Ultrasound', icon: ScanLine, to: '/app/ultrasound', disabled: readonly }, { label: 'Update Health Data', icon: ClipboardPen, to: '/app/data', disabled: readonly },
    { label: 'Open Digital Twin', icon: Dna, to: '/app/twin' }, { label: 'Run What-If Simulation', icon: SlidersHorizontal, to: '/app/twin?tab=whatif', disabled: readonly },
    { label: 'View AI Explanation', icon: Brain, to: '/app/xai' }, { label: 'Generate Health Report', icon: FileText, onClick: () => rep.mutate(), loading: rep.isPending, disabled: readonly },
  ]
  const lifeTiles: [string, string, string][] = [['activity_met_min', 'Activity', 'MET-min/wk'], ['sleep_hours', 'Sleep', 'h/night'], ['glycemic_load', 'Glycemic load', 'GL/day'], ['dietary_fiber', 'Fiber', 'g/day'], ['hydration_l', 'Hydration', 'L/day'], ['exercise_days', 'Exercise', 'days/wk']]
  const bmiSeries = an.data?.clinical?.bmi?.map((x: any) => x.value) ?? []
  return (
    <>
      <PageHeader title={`Welcome${user?.role === 'patient' ? `, ${user.full_name.split(' ')[0]}` : ''}`} badge={p.is_synthetic && <SyntheticBadge />}
        subtitle={user?.role === 'patient' ? 'Your personal health intelligence overview.' : <>Viewing <b>{p.full_name}</b> <span className="text-muted">({p.pseudonym})</span>{p.deidentified && ' — de-identified view'}</>} />

      <Card className="mb-6 overflow-hidden"><div className="grid gap-px bg-line sm:grid-cols-2 lg:grid-cols-4">{actions.map((a) => {
        const inner = <><span className="grid h-9 w-9 place-items-center rounded-xl bg-brand/10 text-brand"><a.icon className="h-[18px] w-[18px]" /></span><span className="flex-1 text-left text-sm font-semibold">{a.label}</span><ArrowRight className="h-4 w-4 text-muted" /></>
        const cls = 'flex w-full items-center gap-3 bg-card p-4 transition hover:bg-soft disabled:opacity-40 disabled:pointer-events-none'
        return a.to ? <Link key={a.label} to={a.to} aria-disabled={a.disabled} className={`${cls} ${a.disabled ? 'opacity-40 pointer-events-none' : ''}`}>{inner}</Link> : <button key={a.label} onClick={a.onClick} disabled={a.disabled || a.loading} className={cls}>{inner}</button>
      })}</div></Card>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-1">
          <CardHeader title="Latest risk assessment" subtitle="Model-derived" icon={<Activity className="h-[18px] w-[18px]" />} action={<Provenance kind="model" />} />
          <CardBody>{r ? (<div className="flex flex-col items-center text-center">
            <RiskGauge score={r.score} low={r.score_low} high={r.score_high} cls={r.risk_class} />
            <p className="mt-1 text-sm font-semibold" style={{ color: riskColor(r.risk_class) }}>{RISK_LABEL[r.risk_class]} model-estimated association</p>
            <p className="mt-1 text-xs text-muted">{fmtDate(r.created_at)} · input completeness {pct(r.completeness)} · heuristic band {fmtNum(r.score_low, 2)}–{fmtNum(r.score_high, 2)}</p>
            <div className="mt-3"><DemoEstimateNote kind={r.output_kind} /></div>
            <Link to="/app/xai" className="mt-3"><Button size="sm" variant="outline"><Brain className="h-4 w-4" />Why this result?</Button></Link></div>
          ) : <EmptyState title="No assessment yet" body="Save some clinical and hormonal data, then run your first assessment." action={!readonly && <Button size="sm" loading={run.isPending} onClick={() => run.mutate()}>Run assessment</Button>} />}</CardBody>
        </Card>

        <Card className="lg:col-span-1">
          <CardHeader title="Profile & data completeness" icon={<CheckCircle2 className="h-[18px] w-[18px]" />} action={<Provenance kind="patient" />} />
          <CardBody className="space-y-4">
            <div className="flex items-center justify-between"><p className="font-display text-3xl font-extrabold">{pct(comp.overall)}</p><Link to="/app/data" className="text-xs font-semibold text-brand">Complete data →</Link></div>
            <div className="space-y-2.5">{Object.entries(comp.per_domain).map(([k, v]: any) => <div key={k}><div className="mb-1 flex justify-between text-xs"><span className="capitalize">{k}</span><span className="text-muted">{pct(v)}</span></div><Progress value={v} tone={v >= 0.8 ? 'ok' : v >= 0.4 ? 'brand' : 'warn'} /></div>)}</div>
            <div className="grid grid-cols-3 gap-2 border-t border-line pt-3 text-center text-xs">{[['Age', p.age], ['BMI', fmtNum(p.bmi)], ['WHR', fmtNum(p.waist_hip_ratio, 2)], ['BP', p.bp_systolic ? `${p.bp_systolic}/${p.bp_diastolic}` : '—'], ['Cycle', p.cycle_regularity ?? '—'], ['mFG', p.mfg_score ?? '—']].map(([l, v]) => <div key={l as string}><p className="text-muted">{l}</p><p className="font-semibold capitalize">{v ?? '—'}</p></div>)}</div>
            <p className="text-xs text-muted">Diagnosis status (clinician-documented): <Badge>{titleCase(p.diagnosis_status)}</Badge></p>
          </CardBody>
        </Card>

        <Card>
          <CardHeader title="Digital Twin status" icon={<Dna className="h-[18px] w-[18px]" />} action={<Provenance kind="sim" />} />
          <CardBody>{d.twin.initialized ? (<div className="space-y-3"><div className="flex items-center gap-2"><span className="relative flex h-3 w-3"><span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-ok/60" /><span className="relative inline-flex h-3 w-3 rounded-full bg-ok" /></span><span className="text-sm font-semibold">Initialised</span><span className="text-xs text-muted">· {d.scenario_count} saved scenario(s)</span></div>
            <div className="grid grid-cols-2 gap-2">{['insulin', 'homa_ir', 'bmi', 'testosterone'].map((k) => <div key={k} className="rounded-xl bg-soft p-2.5"><p className="text-[11px] text-muted">{titleCase(k)}</p><p className="font-display text-lg font-bold">{fmtNum(d.twin.state[k], 1)}</p></div>)}</div>
            <div className="flex gap-2"><Link to="/app/twin" className="flex-1"><Button size="sm" className="w-full">Open twin</Button></Link></div></div>
          ) : <EmptyState title="Twin not initialised" body="Needs saved AMH, LH, FSH, testosterone, glucose, insulin and BMI." action={<Link to="/app/twin"><Button size="sm" variant="outline">Check readiness</Button></Link>} />}</CardBody>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader title="Health trends" subtitle="From saved records only" icon={<History className="h-[18px] w-[18px]" />} />
          <CardBody>{an.isLoading ? <Skeleton className="h-60" /> : (an.data?.risk?.length || Object.keys(an.data?.biomarkers ?? {}).length) ? (
            <TrendChart height={250} series={[...(an.data.risk.length ? [{ name: 'Risk score (model)', data: an.data.risk.map((x: any) => ({ date: x.date, value: x.score })) , color: '#E76F7A'}] : []), ...(an.data.biomarkers.fasting_insulin ? [{ name: 'Fasting insulin (µIU/mL)', data: an.data.biomarkers.fasting_insulin, color: '#3978F6' }] : []), ...(an.data.clinical.bmi ? [{ name: 'BMI', data: an.data.clinical.bmi, color: '#16A394' }] : [])]} />
          ) : <EmptyState title="No trend data yet" body="Trends appear once you have saved at least two time points." />}</CardBody>
        </Card>

        <Card>
          <CardHeader title="Latest ultrasound" icon={<ScanLine className="h-[18px] w-[18px]" />} action={<Provenance kind="lab" />} />
          <CardBody>{scan ? (<div className="space-y-3"><div className="relative overflow-hidden rounded-xl bg-black"><ApiImage path={`/ultrasound/${scan.id}/image`} alt="Latest ultrasound scan" className="mx-auto h-44 w-full" />{scan.is_synthetic && <span className="absolute bottom-2 left-2"><SyntheticBadge /></span>}</div>
            <div className="flex flex-wrap items-center gap-2 text-xs"><span>{fmtDate(scan.scan_date)}</span>{scan.analysis ? <><Badge tone={scan.analysis.quality.status === 'pass' ? 'ok' : scan.analysis.quality.status === 'warn' ? 'warn' : 'alert'}>quality: {scan.analysis.quality.status}</Badge><Badge>{titleCase(scan.analysis.model_status)}</Badge></> : <Badge tone="warn">not analysed</Badge>}</div>
            <Link to="/app/ultrasound"><Button size="sm" variant="outline" className="w-full">Open ultrasound workspace</Button></Link></div>
          ) : <EmptyState title="No scan uploaded" action={!readonly && <Link to="/app/ultrasound"><Button size="sm">Upload ultrasound</Button></Link>} />}</CardBody>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader title="Hormonal biomarker overview" subtitle="Latest saved values · lab ranges shown only if you entered them" icon={<Activity className="h-[18px] w-[18px]" />} action={<Provenance kind="lab" />} />
          <CardBody>{Object.keys(snap.hormonal).length ? <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">{Object.entries(snap.hormonal).filter(([, v]: any) => true).slice(0, 12).map(([k, v]: any) => {
            const out = (v.ref_low != null && v.value < v.ref_low) || (v.ref_high != null && v.value > v.ref_high)
            return <div key={k} className="rounded-xl border border-line p-3"><p className="text-[11px] text-muted">{titleCase(k)}{v.derived && ' (derived)'}</p><p className="font-display text-lg font-bold">{fmtNum(v.value, 2)} <span className="text-xs font-normal text-muted">{v.unit}</span></p><p className="mt-0.5 flex items-center gap-1 text-[11px]">{v.ref_low != null ? <Badge tone={out ? 'warn' : 'ok'}>{out ? 'outside lab range' : 'within lab range'}</Badge> : <span className="text-muted">no lab range</span>}</p></div>
          })}</div> : <EmptyState title="No hormonal data saved" action={!readonly && <Link to="/app/data"><Button size="sm">Add assay results</Button></Link>} />}</CardBody>
        </Card>

        <Card>
          <CardHeader title="Lifestyle scorecards" icon={<Sparkles className="h-[18px] w-[18px]" />} action={<Provenance kind="patient" />} />
          <CardBody><div className="grid grid-cols-2 gap-2">{lifeTiles.map(([k, l, u]) => <div key={k} className="rounded-xl bg-soft p-2.5"><p className="text-[11px] text-muted">{l}</p><p className="font-display text-lg font-bold">{snap.lifestyle[k] ? fmtNum(snap.lifestyle[k].value, 1) : '—'}</p><p className="text-[10px] text-muted">{u}</p></div>)}</div>
            {bmiSeries.length > 1 && <div className="mt-3"><p className="text-[11px] text-muted">BMI trend</p><MiniArea data={bmiSeries} color="#16A394" /></div>}</CardBody>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader title="Personalised insights" subtitle="Rule-based from your saved data · no medical thresholds applied" icon={<Lightbulb className="h-[18px] w-[18px]" />} />
          <CardBody className="grid gap-3 sm:grid-cols-2">{d.insights.map((c: any, i: number) => <motion.div key={i} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: i * 0.05 }} className="rounded-xl border border-line p-3.5"><Badge tone={toneMap[c.tone] ?? 'neutral'}>{c.tone}</Badge><p className="mt-2 text-sm font-semibold">{c.title}</p><p className="mt-1 text-xs leading-relaxed text-muted">{c.body}</p></motion.div>)}</CardBody>
        </Card>

        <Card>
          <CardHeader title="Upcoming assessments" subtitle="Suggested refresh schedule (app default)" icon={<Calendar className="h-[18px] w-[18px]" />} />
          <CardBody className="space-y-2">{d.upcoming.map((u: any) => <div key={u.domain} className="flex items-center justify-between rounded-xl bg-soft px-3 py-2 text-sm"><span className="capitalize">{u.domain}</span><span className={u.overdue ? 'text-xs font-semibold text-warn' : 'text-xs text-muted'}>{u.due ? (u.overdue ? 'due now' : fmtDate(u.due)) : 'no data'}</span></div>)}</CardBody>
        </Card>

        <Card className="lg:col-span-3">
          <CardHeader title="Recent activity" icon={<History className="h-[18px] w-[18px]" />} />
          <CardBody>{d.activity.length ? <ul className="grid gap-x-8 gap-y-2 sm:grid-cols-2">{d.activity.map((a: any, i: number) => <li key={i} className="flex items-center justify-between border-b border-line/60 pb-2 text-sm"><span>{titleCase(a.action.replace('.', ' · '))}</span><span className="text-xs text-muted">{fmtDate(a.at)} · {a.role?.replace('_', ' ')}</span></li>)}</ul> : <p className="text-sm text-muted">No recorded activity yet.</p>}</CardBody>
        </Card>
      </div>
    </>
  )
}
export default function Dashboard() { return <PatientGate>{(pid) => <Body pid={pid} />}</PatientGate> }
