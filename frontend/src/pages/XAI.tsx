import { useMutation, useQuery } from '@tanstack/react-query'
import { Brain, Eye, Layers, Microscope, Sigma, UserSearch } from 'lucide-react'
import { useEffect, useState } from 'react'
import { CartesianGrid, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ReferenceLine, ZAxis, Cell } from 'recharts'
import { ApiImage, ChartCard, PatientGate } from '@/components/common'
import { ChartTooltip, HBars } from '@/components/charts'
import { Badge, Button, Card, CardBody, CardHeader, EmptyState, ErrorState, Notice, PageHeader, Provenance, Skeleton, Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui'
import { api } from '@/lib/api'
import { useRiskHistory, useScans } from '@/lib/queries'
import { fmtDate, fmtNum, pct, RISK_LABEL, titleCase } from '@/lib/utils'
import { Link } from 'react-router-dom'

function Global() {
  const q = useQuery({ queryKey: ['xai-global'], queryFn: () => api<any>('/xai/global'), staleTime: 10 * 60_000 })
  if (q.isLoading) return <Skeleton className="h-96" />
  if (q.isError) return <ErrorState error={q.error} retry={() => q.refetch()} />
  const g = q.data; const top = g.ranking.slice(0, 12)
  const pts = top.flatMap((r: any, i: number) => r.points.map((p: any) => ({ x: p.shap, y: top.length - i, z: p.z, f: r.label })))
  const colorOf = (z: number) => { const t = Math.max(-2, Math.min(2, z)) / 2; return t >= 0 ? `rgb(${Math.round(57 + 190 * t)},${Math.round(120 - 10 * t)},${Math.round(246 - 130 * t)})` : `rgb(${Math.round(57 + 40 * -t)},${Math.round(120 + 90 * -t)},${Math.round(246 - 0 * -t)})` }
  return (
    <div className="space-y-6">
      <Notice tone="warn" title={`Global explanation of "${g.model}" (${g.model_kind})`}>{g.scope_note}</Notice>
      <div className="grid gap-6 xl:grid-cols-2">
        <ChartCard title="Feature importance ranking" subtitle={`Mean |SHAP value| · ${g.method} · ${g.n_explained} reference rows`} icon={<Sigma className="h-[18px] w-[18px]" />} csv={g.ranking.map((r: any) => ({ feature: r.label, mean_abs_shap: r.mean_abs_shap, direction: r.direction }))} csvName="global-shap.csv">
          <HBars data={top.map((r: any) => ({ name: r.label.length > 28 ? r.label.slice(0, 27) + '…' : r.label, value: r.mean_abs_shap }))} /></ChartCard>
        <ChartCard title="SHAP summary plot" subtitle="Each dot = one reference row · x = impact on output · colour = feature value (blue low → red high)" icon={<Layers className="h-[18px] w-[18px]" />}>
          <ResponsiveContainer width="100%" height={28 * top.length + 40}><ScatterChart margin={{ left: 10, right: 20 }}><CartesianGrid horizontal strokeDasharray="3 3" /><XAxis type="number" dataKey="x" tickLine={false} axisLine={false} tick={{ fontSize: 11 }} /><YAxis type="number" dataKey="y" domain={[0.5, top.length + 0.5]} ticks={top.map((_: any, i: number) => top.length - i)} tickFormatter={(v) => { const r = top[top.length - v]; return r ? (r.label.length > 22 ? r.label.slice(0, 21) + '…' : r.label) : '' }} width={150} tickLine={false} axisLine={false} tick={{ fontSize: 11 }} /><ZAxis range={[26, 26]} /><ReferenceLine x={0} stroke="#98A2B3" />
            <Tooltip content={({ active, payload }: any) => active && payload?.length ? <div className="rounded-lg border border-line bg-card px-3 py-2 text-xs shadow-xl"><b>{payload[0].payload.f}</b><br />SHAP {payload[0].payload.x.toFixed(4)} · z={payload[0].payload.z}</div> : null} />
            <Scatter data={pts}>{pts.map((p: any, i: number) => <Cell key={i} fill={colorOf(p.z)} fillOpacity={0.8} />)}</Scatter></ScatterChart></ResponsiveContainer></ChartCard>
      </div>
      <Card><CardHeader title="Model-wide behaviour" subtitle="Impact direction where supported" /><CardBody className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">{top.map((r: any) => <div key={r.feature} className="flex items-center justify-between rounded-xl bg-soft px-3 py-2 text-xs"><span className="font-medium">{r.label}</span><Badge tone={r.direction.includes('increase') ? 'alert' : r.direction.includes('decrease') ? 'ok' : 'neutral'}>{r.direction.replace('higher values ', '↑ ')}</Badge></div>)}</CardBody></Card>
      <Notice tone="info">The research paper reports its own KernelSHAP global importances (antral follicle count, LH/FSH, AMH, free testosterone, mFG, fasting insulin). Those are reported results for the authors' trained model — see <Link to="/app/research" className="font-semibold text-brand underline">Research Results</Link>. They are <b>not</b> hardcoded here and are not assumed to drive any individual's result.</Notice>
    </div>
  )
}

function Local({ pid }: { pid: string }) {
  const h = useRiskHistory(pid); const [aid, setAid] = useState<string>()
  useEffect(() => { if (h.data?.length && !h.data.find((x) => x.id === aid)) setAid(h.data[0].id) }, [h.data, aid])
  const a = h.data?.find((x) => x.id === aid)
  const shap = useQuery({ queryKey: ['xai-shap', aid], queryFn: () => api<any>('/xai/shap', { body: { assessment_id: aid } }), enabled: !!aid })
  const lime = useQuery({ queryKey: ['xai-lime', aid], queryFn: () => api<any>('/xai/lime', { body: { assessment_id: aid } }), enabled: !!aid })
  if (h.isLoading) return <Skeleton className="h-96" />
  if (!h.data?.length) return <EmptyState title="No assessment to explain yet" body="Run a risk assessment first." action={<Link to="/app/risk"><Button>Go to risk assessment</Button></Link>} />
  const s = shap.data
  const up = s?.contributions?.filter((c: any) => c.shap > 0).slice(0, 3).map((c: any) => `${c.label} (${fmtNum(c.value, 2)})`) ?? []; const dn = s?.contributions?.filter((c: any) => c.shap < 0).slice(0, 3).map((c: any) => `${c.label} (${fmtNum(c.value, 2)})`) ?? []
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-3"><label className="text-sm font-semibold" htmlFor="asm">Assessment</label><select id="asm" value={aid} onChange={(e) => setAid(e.target.value)} className="h-10 rounded-xl border border-line bg-card px-3 text-sm">{h.data.map((x) => <option key={x.id} value={x.id}>{fmtDate(x.created_at)} · score {fmtNum(x.score, 2)} ({x.output_kind === 'demo_estimate' ? 'demo' : 'trained'})</option>)}</select>
        {a && <Badge tone="violet">confidence by completeness: {pct(a.completeness)}</Badge>}</div>
      {a && <Card><CardBody className="flex flex-wrap items-center justify-between gap-4"><div><p className="text-xs text-muted">Model output</p><p className="font-display text-3xl font-extrabold">{fmtNum(a.score, 2)} <span className="text-base font-medium text-muted">· {RISK_LABEL[a.risk_class]}</span></p></div>
        <div className="max-w-xl text-sm text-muted"><b className="text-fg">Patient-specific rationale.</b> {shap.isLoading ? 'Computing…' : s?.status === 'ok' ? <>The output was pushed <span className="font-semibold text-alert">up</span> mainly by {up.join(', ') || 'no single factor'}{dn.length ? <> and pulled <span className="font-semibold text-ok">down</span> by {dn.join(', ')}</> : ''}. {a.missing.length} input(s) were missing and contributed nothing.</> : 'Not available.'}</div></CardBody></Card>}
      <div className="grid gap-6 xl:grid-cols-2">
        <ChartCard title="Local SHAP contributions" subtitle={s?.status === 'ok' ? `KernelSHAP · base value ${s.base_value} → output ${s.prediction} · additivity gap ${s.additivity_gap}` : 'KernelSHAP'} icon={<Sigma className="h-[18px] w-[18px]" />} csv={s?.contributions?.map((c: any) => ({ feature: c.label, value: c.value, shap: c.shap }))} csvName="local-shap.csv" action={<Provenance kind="model" />}>
          {shap.isLoading || !shap.data ? <Skeleton className="h-64" /> : shap.isError ? <ErrorState error={shap.error} /> : s.status !== 'ok' ? <Notice tone="warn">{s.reason}</Notice> : <><HBars signed data={s.contributions.slice(0, 12).map((c: any) => ({ name: c.label.length > 26 ? c.label.slice(0, 25) + '…' : c.label, value: c.shap }))} /><p className="mt-2 text-xs text-muted">{s.scope_note}</p></>}</ChartCard>
        <ChartCard title="LIME local rules" subtitle={lime.data?.status === 'ok' ? `Local surrogate R² ${lime.data.local_fit_r2}` : 'LIME'} icon={<UserSearch className="h-[18px] w-[18px]" />} action={<Provenance kind="model" />}>
          {lime.isLoading || !lime.data ? <Skeleton className="h-64" /> : lime.isError ? <ErrorState error={lime.error} /> : lime.data.status !== 'ok' ? <Notice tone="warn">{lime.data.reason}</Notice> : <ul className="space-y-2">{lime.data.rules.map((r: any, i: number) => <li key={i} className="flex items-center justify-between gap-3 rounded-xl border border-line px-3 py-2 text-sm"><span><span className="font-mono text-xs">{r.rule}</span>{r.label && <span className="block text-[11px] text-muted">{r.label}</span>}</span><Badge tone={r.weight > 0 ? 'alert' : 'ok'}>{r.weight > 0 ? '+' : ''}{r.weight.toFixed(3)}</Badge></li>)}</ul>}</ChartCard>
      </div>
      <div className="grid gap-6 md:grid-cols-2">
        <Card><CardHeader title="Missing data" /><CardBody>{a?.missing.length ? <div className="flex flex-wrap gap-1.5">{a.missing.map((m: string) => <Badge key={m} tone="warn">{titleCase(m)}</Badge>)}</div> : <p className="text-sm text-ok">No missing inputs.</p>}</CardBody></Card>
        <Card><CardHeader title="Prediction limitations" /><CardBody><ul className="space-y-1.5 text-xs text-muted">{[...(a?.limitations ?? []), ...(s?.limitations ?? []), ...(lime.data?.limitations ?? [])].map((l: string, i: number) => <li key={i}>• {l}</li>)}</ul></CardBody></Card>
      </div>
    </div>
  )
}

function Visual({ pid }: { pid: string }) {
  const scans = useScans(pid); const [sid, setSid] = useState<string>()
  useEffect(() => { if (scans.data?.length && !scans.data.find((s: any) => s.id === sid)) setSid(scans.data[0].id) }, [scans.data, sid])
  const cam = useMutation({ mutationFn: () => api<any>('/xai/gradcam', { body: { scan_id: sid } }) })
  useEffect(() => { cam.reset() }, [sid]) // eslint-disable-line
  if (scans.isLoading) return <Skeleton className="h-96" />
  if (!scans.data?.length) return <EmptyState title="No ultrasound scans" body="Upload a scan to view the visual explanation workflow." action={<Link to="/app/ultrasound"><Button>Upload ultrasound</Button></Link>} />
  const c = cam.data
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-3"><select aria-label="Scan" value={sid} onChange={(e) => setSid(e.target.value)} className="h-10 rounded-xl border border-line bg-card px-3 text-sm">{scans.data.map((s: any) => <option key={s.id} value={s.id}>{fmtDate(s.scan_date)}{s.is_synthetic ? ' · synthetic phantom' : ''}</option>)}</select><Button loading={cam.isPending} onClick={() => cam.mutate()}><Microscope className="h-4 w-4" />Generate Grad-CAM++</Button></div>
      <div className="grid gap-6 lg:grid-cols-2">
        <Card><CardHeader title="Original ultrasound" icon={<Eye className="h-[18px] w-[18px]" />} /><CardBody><div className="overflow-hidden rounded-xl bg-black"><ApiImage path={`/ultrasound/${sid}/image`} alt="Original scan" className="mx-auto max-h-96 w-full" /></div></CardBody></Card>
        <Card><CardHeader title="Grad-CAM++ heatmap overlay" icon={<Brain className="h-[18px] w-[18px]" />} action={<Provenance kind="model" />} /><CardBody>
          {!c ? <EmptyState title="Not generated" body="Press “Generate Grad-CAM++”. The heatmap is only produced from a trained CNN." /> : c.status === 'unavailable' ? <Notice tone="warn" title="Heatmap unavailable — nothing was fabricated">{c.reason}<p className="mt-2 text-xs">{c.how_to_enable}</p></Notice>
            : <div className="grid grid-cols-2 gap-3">{[['heatmap_png_b64', 'Heatmap'], ['overlay_png_b64', 'Overlay']].map(([k, l]) => <figure key={k}><img alt={l} src={`data:image/png;base64,${c[k]}`} className="rounded-lg" /><figcaption className="mt-1 text-center text-xs text-muted">{l}</figcaption></figure>)}<p className="col-span-2 text-xs text-muted">{c.notes} Target layer: {c.target_layer}.</p></div>}</CardBody></Card>
      </div>
      <Notice tone="info" title="Explainability notes">Grad-CAM++ highlights image regions that influenced a <i>trained</i> network's output (the research reports saliency over peripheral follicle rings and central stroma). It indicates model attention, not a lesion segmentation or a diagnosis. The preprocessed-stage images and the exploratory classical overlay are available in the Ultrasound workspace.</Notice>
    </div>
  )
}

export default function XAI() {
  return <PatientGate>{(pid) => (<>
    <PageHeader title="Explainable AI" subtitle="Three levels of interpretability: global model behaviour, local patient-specific rationale, and visual saliency. All attributions are computed from the active model — never hardcoded." />
    <Tabs defaultValue="local"><TabsList><TabsTrigger value="local">Local (this patient)</TabsTrigger><TabsTrigger value="global">Global (model-wide)</TabsTrigger><TabsTrigger value="visual">Visual (Grad-CAM++)</TabsTrigger></TabsList>
      <TabsContent value="local"><Local pid={pid} /></TabsContent><TabsContent value="global"><Global /></TabsContent><TabsContent value="visual"><Visual pid={pid} /></TabsContent></Tabs></>)}</PatientGate>
}
