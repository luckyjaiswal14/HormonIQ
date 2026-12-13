import { useQuery } from '@tanstack/react-query'
import { Activity, BarChart3, Dna, FlaskConical, HeartPulse, Printer, Sigma, Trophy } from 'lucide-react'
import { useMemo, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { ChartCard, PatientGate } from '@/components/common'
import { ChartTooltip, HBars, TrendChart, TwinChart } from '@/components/charts'
import { Badge, Button, EmptyState, ErrorState, Input, PageHeader, Progress, Skeleton, SyntheticBadge } from '@/components/ui'
import { api } from '@/lib/api'
import { useAnalytics, useTwin } from '@/lib/queries'
import { cn, pct, SERIES, titleCase } from '@/lib/utils'

const lastN = (m: number | null) => (m ? new Date(Date.now() - m * 30.4 * 864e5).toISOString().slice(0, 10) : undefined)
const BIO = ['amh', 'lh', 'fsh', 'total_testosterone', 'free_testosterone', 'fasting_glucose', 'fasting_insulin', 'homa_ir', 'lh_fsh_ratio', 'shbg', 'dheas']

function Body({ pid }: { pid: string }) {
  const [range, setRange] = useState<number | null>(null); const [start, setStart] = useState(''); const [end, setEnd] = useState(''); const [bio, setBio] = useState<string[]>(['fasting_insulin', 'homa_ir'])
  const s = start || lastN(range); const e = end || undefined
  const q = useAnalytics(pid, s, e); const twin = useTwin(pid)
  const glob = useQuery({ queryKey: ['xai-global'], queryFn: () => api<any>('/xai/global'), staleTime: 10 * 60_000 })
  const met = useQuery({ queryKey: ['research-metrics'], queryFn: () => api<any>('/research/metrics'), staleTime: Infinity })
  const d = q.data
  const scen = useMemo(() => (twin.data?.scenarios ?? []).slice(0, 3).map((x: any, i: number) => ({ ...x, color: x.kind === 'baseline' ? '#98A2B3' : SERIES[i % SERIES.length] })), [twin.data])
  if (q.isLoading) return <Skeleton className="h-[600px]" />
  if (q.isError) return <ErrorState error={q.error} retry={() => q.refetch()} />
  const csvOf = (o: Record<string, any[]>) => Object.entries(o).flatMap(([k, rows]) => rows.map((r: any) => ({ series: k, ...r })))
  const bioSeries = bio.filter((k) => d.biomarkers[k]).map((k, i) => ({ name: `${titleCase(k)} (${d.biomarkers[k][0].unit})`, data: d.biomarkers[k], color: SERIES[i % SERIES.length] }))
  const ref = bio.length === 1 ? d.biomarkers[bio[0]]?.[d.biomarkers[bio[0]].length - 1] : null
  return (
    <>
      <PageHeader title="Analytics" badge={d.synthetic && <SyntheticBadge />} subtitle="Interactive views of saved records, model outputs and twin projections. Nothing here is fabricated: empty charts mean no data has been saved for that range."
        actions={<><div className="flex rounded-xl bg-soft p-0.5">{([['1M', 1], ['3M', 3], ['6M', 6], ['1Y', 12], ['All', null]] as const).map(([l, m]) => <button key={l} onClick={() => { setRange(m); setStart(''); setEnd('') }} aria-pressed={range === m && !start} className={cn('rounded-lg px-3 py-1.5 text-xs font-semibold', range === m && !start ? 'bg-card shadow-sm' : 'text-muted')}>{l}</button>)}</div>
          <Input type="date" aria-label="Start date" className="h-9 w-36" value={start} onChange={(x) => setStart(x.target.value)} /><Input type="date" aria-label="End date" className="h-9 w-36" value={end} onChange={(x) => setEnd(x.target.value)} />
          <Button variant="outline" size="sm" onClick={() => window.print()}><Printer className="h-4 w-4" />Print / PDF</Button></>} />
      <div className="grid gap-6 xl:grid-cols-2">
        <ChartCard className="xl:col-span-2" title="Hormonal biomarker trends" subtitle="Canonical units · shaded band = laboratory range you entered (single-analyte view)" icon={<FlaskConical className="h-[18px] w-[18px]" />} csv={csvOf(d.biomarkers)} csvName="biomarkers.csv">
          <div className="mb-3 flex flex-wrap gap-1.5">{BIO.filter((k) => d.biomarkers[k]).map((k) => <button key={k} onClick={() => setBio((p) => (p.includes(k) ? p.filter((x) => x !== k) : [...p, k]))} aria-pressed={bio.includes(k)} className={cn('rounded-full border px-3 py-1 text-xs font-medium', bio.includes(k) ? 'border-brand bg-brand/10 text-brand' : 'border-line text-muted hover:bg-soft')}>{titleCase(k)}</button>)}</div>
          {bioSeries.length ? <TrendChart series={bioSeries} height={300} refLow={ref?.ref_low} refHigh={ref?.ref_high} /> : <EmptyState title="No biomarker data in this range" />}</ChartCard>
        <ChartCard title="Clinical measurements over time" icon={<HeartPulse className="h-[18px] w-[18px]" />} csv={csvOf(d.clinical)} csvName="clinical.csv">
          {Object.keys(d.clinical).length ? <TrendChart height={260} series={['bmi', 'waist_hip_ratio', 'bp_systolic'].filter((k) => d.clinical[k]).map((k, i) => ({ name: titleCase(k), data: d.clinical[k] }))} /> : <EmptyState title="No clinical data in this range" />}</ChartCard>
        <ChartCard title="Lifestyle changes" icon={<Activity className="h-[18px] w-[18px]" />} csv={csvOf(d.lifestyle)} csvName="lifestyle.csv">
          {Object.keys(d.lifestyle).length ? <TrendChart height={260} series={['glycemic_load', 'sleep_hours', 'dietary_fiber'].filter((k) => d.lifestyle[k]).map((k) => ({ name: titleCase(k), data: d.lifestyle[k] }))} /> : <EmptyState title="No lifestyle data in this range" />}</ChartCard>
        <ChartCard title="PCOS risk estimates over time" subtitle="Model outputs (demo or trained) with heuristic bands" icon={<Activity className="h-[18px] w-[18px]" />} csv={d.risk} csvName="risk.csv">
          {d.risk.length ? <TrendChart height={260} domain={[0, 1]} series={[{ name: 'Score', color: '#E76F7A', data: d.risk.map((r: any) => ({ date: r.date, value: r.score })) }]} /> : <EmptyState title="No assessments in this range" />}
          {d.risk.some((r: any) => r.kind === 'demo_estimate') && <p className="mt-2 text-xs font-semibold text-warn">Includes DEMONSTRATION estimates (not calibrated probabilities).</p>}</ChartCard>
        <ChartCard title="Data completeness" subtitle={`Overall ${pct(d.completeness.overall)}`} icon={<BarChart3 className="h-[18px] w-[18px]" />}>
          <div className="space-y-3">{Object.entries(d.completeness.per_domain).map(([k, v]: any) => <div key={k}><div className="mb-1 flex justify-between text-xs"><span className="capitalize font-medium">{k}</span><span className="text-muted">{pct(v)}{d.completeness.missing[k].length ? ` · missing: ${d.completeness.missing[k].slice(0, 4).map((m: string) => titleCase(m)).join(', ')}${d.completeness.missing[k].length > 4 ? '…' : ''}` : ''}</span></div><Progress value={v} tone={v > 0.8 ? 'ok' : v > 0.4 ? 'brand' : 'warn'} /></div>)}</div></ChartCard>
        <ChartCard className="xl:col-span-2" title="Digital Twin trajectories · baseline vs intervention" subtitle="Research-model projections (assumed uncertainty envelope)" icon={<Dna className="h-[18px] w-[18px]" />}>
          {twin.data?.initialized && scen.length ? <div className="grid gap-6 md:grid-cols-2">{[['homa_ir', 'HOMA-IR'], ['bmi', 'BMI']].map(([k, l]) => <div key={k}><p className="mb-1 text-xs font-semibold">{l}</p><TwinChart scenarios={scen} k={k} height={230} /></div>)}</div> : <EmptyState title="Digital Twin not initialised" />}</ChartCard>
        <ChartCard title="Feature importance (active model)" subtitle={glob.data?.scope_note?.slice(0, 120) + '…'} icon={<Sigma className="h-[18px] w-[18px]" />}>
          {glob.data ? <HBars data={glob.data.ranking.slice(0, 8).map((r: any) => ({ name: r.label.slice(0, 26), value: r.mean_abs_shap }))} /> : <Skeleton className="h-60" />}</ChartCard>
        <ChartCard title="Model performance — reported research results" subtitle="Reported by the authors; not reproduced by this application" icon={<Trophy className="h-[18px] w-[18px]" />} action={<Badge tone="warn">reported</Badge>}>
          {met.data ? <ResponsiveContainer width="100%" height={250}><BarChart data={met.data.ablation.map((a: any) => ({ name: a.variant.replace('Without ', 'w/o ').replace(' & clinical assays', '').replace(' / lifestyle feeds', ''), accuracy: a.accuracy }))} margin={{ left: -20 }}><CartesianGrid vertical={false} strokeDasharray="3 3" /><XAxis dataKey="name" tick={{ fontSize: 10 }} tickLine={false} axisLine={false} interval={0} height={50} /><YAxis domain={[75, 95]} tick={{ fontSize: 11 }} tickLine={false} axisLine={false} /><Tooltip content={<ChartTooltip unit="%" />} /><Bar dataKey="accuracy" radius={6}>{met.data.ablation.map((_: any, i: number) => <Cell key={i} fill={i === 4 ? '#3978F6' : '#98A2B3'} />)}</Bar></BarChart></ResponsiveContainer> : <Skeleton className="h-60" />}</ChartCard>
      </div>
    </>
  )
}
export default function Analytics() { return <PatientGate>{(pid) => <Body pid={pid} />}</PatientGate> }
