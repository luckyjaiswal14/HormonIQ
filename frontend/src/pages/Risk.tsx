import { useQuery } from '@tanstack/react-query'
import { Activity, AlertTriangle, Brain, Cpu, History, Info } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { DemoEstimateNote, PatientGate, RiskGauge } from '@/components/common'
import { ChartCard } from '@/components/common'
import { HBars, TrendChart } from '@/components/charts'
import { Badge, Button, Card, CardBody, CardHeader, EmptyState, ErrorState, Notice, PageHeader, Progress, Provenance, Skeleton } from '@/components/ui'
import { api } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { useRiskHistory, useRunRisk } from '@/lib/queries'
import { fmtDate, fmtNum, pct, RISK_LABEL, riskColor, titleCase } from '@/lib/utils'

function Body({ pid }: { pid: string }) {
  const { user } = useAuth(); const hist = useRiskHistory(pid); const [sel, setSel] = useState<string>()
  const info = useQuery({ queryKey: ['model-info'], queryFn: () => api<any>('/prediction/model-info') })
  const run = useRunRisk(pid, (r) => setSel(r.id))
  useEffect(() => { if (hist.data?.length && !hist.data.find((h) => h.id === sel)) setSel(hist.data[0].id) }, [hist.data, sel])
  const r = hist.data?.find((h) => h.id === sel)
  const ro = user?.role === 'research_admin'
  return (
    <>
      <PageHeader title="PCOS risk assessment" subtitle="Run the active model on your saved multimodal data. Results are saved to your history." actions={!ro && <Button loading={run.isPending} onClick={() => run.mutate()}><Activity className="h-4 w-4" />Run new assessment</Button>} />
      {info.data && <Notice tone={info.data.kind === 'demo' ? 'warn' : 'info'} className="mb-6" title={`Active model: ${info.data.name} v${info.data.version} (${info.data.kind})`}>
        {info.data.kind === 'demo' ? <>This is a <b>transparent demonstration scorer</b> with fixed illustrative weights — not trained, not calibrated, not clinically validated. Its 0–1 value is an index, <u>not</u> a probability. Plug in a trained checkpoint (see docs/MODEL_INTEGRATION.md) to replace it without changing the app.</> : info.data.description}</Notice>}
      {hist.isLoading ? <Skeleton className="h-80" /> : hist.isError ? <ErrorState error={hist.error} retry={() => hist.refetch()} /> : !r ? <EmptyState title="No assessments yet" body="Save at least four model inputs (e.g. BMI, AMH, LH, FSH) and run your first assessment." action={!ro && <Button loading={run.isPending} onClick={() => run.mutate()}>Run assessment</Button>} /> : (
        <div className="grid gap-6 lg:grid-cols-3">
          <Card><CardHeader title="Result" subtitle={fmtDate(r.created_at)} icon={<Activity className="h-[18px] w-[18px]" />} action={<Provenance kind="model" />} /><CardBody className="flex flex-col items-center text-center">
            <RiskGauge score={r.score} low={r.score_low} high={r.score_high} cls={r.risk_class} size={220} />
            <p className="mt-1 font-display text-lg font-bold" style={{ color: riskColor(r.risk_class) }}>{RISK_LABEL[r.risk_class]} model-estimated association</p>
            <p className="mt-1 text-xs text-muted">Heuristic sensitivity band {fmtNum(r.score_low, 2)}–{fmtNum(r.score_high, 2)} (not a statistical CI)</p>
            <div className="mt-3"><DemoEstimateNote kind={r.output_kind} /></div>
            <div className="mt-4 w-full text-left"><div className="mb-1 flex justify-between text-xs"><span>Data completeness</span><b>{pct(r.completeness)}</b></div><Progress value={r.completeness} tone={r.completeness > 0.75 ? 'ok' : 'warn'} /></div>
            <Link to="/app/xai" className="mt-5 w-full"><Button variant="outline" className="w-full"><Brain className="h-4 w-4" />Explain this result</Button></Link></CardBody></Card>

          <ChartCard className="lg:col-span-2" title="Contributing features" subtitle="Exact per-feature terms of the demo scorer's logit (red raises the output, green lowers it)" icon={<Cpu className="h-[18px] w-[18px]" />} csv={r.contributions.map((c: any) => ({ feature: c.label, value: c.value, unit: c.unit, contribution: c.contribution }))} csvName="contributions.csv">
            {r.contributions.length ? <HBars signed data={r.contributions.slice(0, 10).map((c: any) => ({ name: c.label.length > 26 ? c.label.slice(0, 25) + '…' : c.label, value: c.contribution }))} /> : <p className="text-sm text-muted">This model does not expose per-feature terms. Use the XAI page (SHAP/LIME).</p>}</ChartCard>

          <Card><CardHeader title="Inputs used" subtitle={`${Object.keys(r.features_used).length} of ${Object.keys(r.features_used).length + r.missing.length}`} /><CardBody className="max-h-72 space-y-1.5 overflow-y-auto">{r.contributions.map((c: any) => <div key={c.feature} className="flex justify-between text-xs"><span className="text-muted">{c.label}</span><b>{fmtNum(c.value, 2)} {c.unit}</b></div>)}</CardBody></Card>
          <Card><CardHeader title="Missing inputs" subtitle="Not imputed — they simply contribute nothing" icon={<AlertTriangle className="h-[18px] w-[18px] text-warn" />} /><CardBody>{r.missing.length ? <div className="flex flex-wrap gap-1.5">{r.missing.map((m: string) => <Badge key={m} tone="warn">{titleCase(m)}</Badge>)}</div> : <p className="text-sm text-ok">No missing inputs.</p>}<Link to="/app/data" className="mt-3 inline-block text-xs font-semibold text-brand">Add data →</Link></CardBody></Card>
          <Card><CardHeader title="Limitations" icon={<Info className="h-[18px] w-[18px]" />} /><CardBody><ul className="space-y-2 text-xs leading-relaxed text-muted">{r.limitations.map((l: string, i: number) => <li key={i}>• {l}</li>)}</ul></CardBody></Card>

          <ChartCard className="lg:col-span-3" title="Assessment history" subtitle="Each point is a saved model output" icon={<History className="h-[18px] w-[18px]" />} csv={hist.data!.map((h) => ({ date: h.created_at, score: h.score, class: h.risk_class, kind: h.output_kind, completeness: h.completeness }))} csvName="risk-history.csv">
            <div className="grid gap-6 lg:grid-cols-2"><TrendChart height={220} domain={[0, 1]} series={[{ name: 'Score', color: '#E76F7A', data: [...hist.data!].reverse().map((h) => ({ date: h.created_at.slice(0, 10), value: h.score })) }]} />
              <div className="overflow-x-auto"><table className="w-full text-sm"><thead><tr className="text-left text-xs text-muted"><th className="pb-2">Date</th><th>Score</th><th>Class</th><th>Complete</th><th>Model</th></tr></thead><tbody>{hist.data!.map((h) => <tr key={h.id} onClick={() => setSel(h.id)} className={`cursor-pointer border-t border-line hover:bg-soft ${h.id === sel ? 'bg-brand/5' : ''}`}><td className="py-2">{fmtDate(h.created_at)}</td><td className="font-semibold">{fmtNum(h.score, 2)}</td><td>{RISK_LABEL[h.risk_class]}</td><td>{pct(h.completeness)}</td><td><Badge tone={h.output_kind === 'demo_estimate' ? 'warn' : 'violet'}>{h.output_kind === 'demo_estimate' ? 'demo' : 'trained'}</Badge></td></tr>)}</tbody></table></div></div></ChartCard>
        </div>)}
    </>
  )
}
export default function Risk() { return <PatientGate>{(pid) => <Body pid={pid} />}</PatientGate> }
