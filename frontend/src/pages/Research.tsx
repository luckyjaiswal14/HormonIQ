import { useQuery } from '@tanstack/react-query'
import { AlertTriangle, BookOpen, FlaskConical, GitCompare, Layers, ListChecks, Target, TrendingUp } from 'lucide-react'
import { Bar, BarChart, CartesianGrid, Cell, ComposedChart, Legend, Line, ResponsiveContainer, Scatter, Tooltip, XAxis, YAxis, LabelList, ReferenceLine } from 'recharts'
import { ChartCard } from '@/components/common'
import { ChartTooltip, HBars } from '@/components/charts'
import { Badge, Card, CardBody, CardHeader, ErrorState, Notice, PageHeader, Skeleton, Stat } from '@/components/ui'
import { api } from '@/lib/api'
import { COLORS } from '@/lib/utils'

const Th = ({ children }: { children: React.ReactNode }) => <th className="pb-2 pr-4 text-left text-xs font-medium text-muted">{children}</th>
const Rep = () => <Badge tone="warn" className="uppercase">reported</Badge>

export default function Research() {
  const q = useQuery({ queryKey: ['research-metrics'], queryFn: () => api<any>('/research/metrics'), staleTime: Infinity })
  if (q.isLoading) return <Skeleton className="h-[700px]" />
  if (q.isError) return <ErrorState error={q.error} retry={() => q.refetch()} />
  const m = q.data; const h = m.headline
  const roc = m.roc.illustrative_curves.test.map((p: any, i: number) => ({ fpr: p.fpr, test: p.tpr, train: m.roc.illustrative_curves.train[i].tpr, chance: p.fpr }))
  const cm = m.confusion.rates
  return (
    <>
      <PageHeader title={m.title} badge={<Badge tone="warn">Reported results · not reproduced</Badge>} subtitle="Metrics below are transcribed from the project's research paper draft and internship presentation." />
      <Notice tone="warn" className="mb-6" title={m.provenance.status}>{m.provenance.statement}<p className="mt-1 text-xs">Source: {m.provenance.source}</p></Notice>

      <div className="mb-6 grid grid-cols-2 gap-4 md:grid-cols-5">{[['Test accuracy', `${h.accuracy.toFixed(2)}%`, COLORS.brand], ['Sensitivity', `${h.sensitivity.toFixed(2)}%`, COLORS.ok], ['Specificity', `${h.specificity.toFixed(2)}%`, COLORS.cyan], ['F1-score', `${h.f1.toFixed(2)}%`, COLORS.violet], ['ROC-AUC', h.roc_auc.toFixed(4), COLORS.warn]].map(([l, v, c]) => <Stat key={l} label={l} value={v} tone={c} sub={<Rep />} />)}</div>

      <div className="grid gap-6 xl:grid-cols-2">
        <ChartCard title="ROC curve" subtitle={`Reported AUC — test ${m.roc.reported_auc.test} · validation ${m.roc.reported_auc.validation} · train ${m.roc.reported_auc.train}`} icon={<TrendingUp className="h-[18px] w-[18px]" />} action={<Badge tone="warn">illustrative curves</Badge>}>
          <ResponsiveContainer width="100%" height={320}><ComposedChart data={roc} margin={{ left: -10, right: 10 }}><CartesianGrid strokeDasharray="3 3" /><XAxis type="number" dataKey="fpr" domain={[0, 1]} tick={{ fontSize: 11 }} label={{ value: 'False positive rate', position: 'insideBottom', offset: -2, fontSize: 11 }} height={40} /><YAxis domain={[0, 1]} tick={{ fontSize: 11 }} label={{ value: 'True positive rate', angle: -90, position: 'insideLeft', fontSize: 11 }} />
            <Tooltip content={<ChartTooltip />} /><Legend wrapperStyle={{ fontSize: 11 }} />
            <Line dataKey="chance" name="Chance" stroke="#98A2B3" strokeDasharray="2 4" dot={false} /><Line dataKey="train" name="Train (AUC 0.981, illustrative)" stroke={COLORS.cyan} strokeDasharray="6 4" dot={false} strokeWidth={2} /><Line dataKey="test" name="Test (AUC 0.962, illustrative)" stroke={COLORS.brand} strokeDasharray="6 4" dot={false} strokeWidth={2.4} />
            <Scatter name="Reported test operating point" data={[{ fpr: m.roc.operating_point.fpr, test: m.roc.operating_point.tpr }]} dataKey="test" fill={COLORS.alert} shape="diamond" /></ComposedChart></ResponsiveContainer>
          <p className="mt-2 text-xs text-muted">{m.roc.illustrative_note} The red diamond is the reported test sensitivity ({(m.roc.operating_point.tpr * 100).toFixed(1)}%) at 1 − specificity ({(m.roc.operating_point.fpr * 100).toFixed(1)}%).</p></ChartCard>

        <ChartCard title="Confusion matrix (normalised rates)" subtitle="Derived from reported sensitivity and specificity" icon={<Layers className="h-[18px] w-[18px]" />}>
          <div className="mx-auto grid max-w-md grid-cols-[auto_1fr_1fr] gap-2 text-center text-sm"><span /><span className="text-xs font-semibold text-muted">Predicted negative</span><span className="text-xs font-semibold text-muted">Predicted positive</span>
            <span className="self-center text-right text-xs font-semibold text-muted">Actual negative</span><div className="rounded-xl bg-ok/15 p-6"><p className="font-display text-3xl font-extrabold text-ok">{(cm.true_negative_rate * 100).toFixed(1)}%</p><p className="text-xs">true negative rate</p></div><div className="rounded-xl bg-alert/10 p-6"><p className="font-display text-3xl font-extrabold text-alert">{(cm.false_positive_rate * 100).toFixed(1)}%</p><p className="text-xs">false positive rate</p></div>
            <span className="self-center text-right text-xs font-semibold text-muted">Actual positive</span><div className="rounded-xl bg-alert/10 p-6"><p className="font-display text-3xl font-extrabold text-alert">{(cm.false_negative_rate * 100).toFixed(1)}%</p><p className="text-xs">false negative rate</p></div><div className="rounded-xl bg-ok/15 p-6"><p className="font-display text-3xl font-extrabold text-ok">{(cm.true_positive_rate * 100).toFixed(1)}%</p><p className="text-xs">true positive rate</p></div></div>
          <p className="mt-4 text-xs text-muted">{m.confusion.note}</p></ChartCard>

        <ChartCard title="Ablation study" subtitle="Accuracy (%) when removing each component" icon={<GitCompare className="h-[18px] w-[18px]" />} action={<Rep />} csv={m.ablation} csvName="ablation-reported.csv">
          <ResponsiveContainer width="100%" height={300}><BarChart data={m.ablation.map((a: any) => ({ ...a, name: a.variant.replace('Without ', 'w/o ').replace(' & clinical assays', '').replace(' / lifestyle feeds', '').replace(' module', '') }))} margin={{ left: -15, top: 18 }}><CartesianGrid vertical={false} strokeDasharray="3 3" /><XAxis dataKey="name" tick={{ fontSize: 10 }} tickLine={false} axisLine={false} interval={0} height={48} /><YAxis domain={[75, 95]} tick={{ fontSize: 11 }} tickLine={false} axisLine={false} /><Tooltip content={<ChartTooltip unit="%" />} />
            <Bar dataKey="accuracy" name="Accuracy" radius={8}>{m.ablation.map((_: any, i: number) => <Cell key={i} fill={i === 4 ? COLORS.brand : '#98A2B3'} />)}<LabelList dataKey="accuracy" position="top" fontSize={11} formatter={(v: any) => `${v.toFixed(2)}`} /></Bar></BarChart></ResponsiveContainer></ChartCard>

        <ChartCard title="Model comparison" subtitle="Accuracy (%) against published baselines as reported in the paper" icon={<Target className="h-[18px] w-[18px]" />} action={<Rep />} csv={m.comparison} csvName="comparison-reported.csv">
          <ResponsiveContainer width="100%" height={300}><BarChart data={m.comparison} layout="vertical" margin={{ left: 20, right: 30 }}><CartesianGrid horizontal={false} strokeDasharray="3 3" /><XAxis type="number" domain={[80, 95]} tick={{ fontSize: 11 }} tickLine={false} axisLine={false} /><YAxis type="category" dataKey="model" width={170} tick={{ fontSize: 11 }} tickLine={false} axisLine={false} /><Tooltip content={<ChartTooltip unit="%" />} />
            <Bar dataKey="accuracy" name="Accuracy" radius={6}>{m.comparison.map((c: any, i: number) => <Cell key={i} fill={c.proposed ? COLORS.brand : '#98A2B3'} />)}<LabelList dataKey="accuracy" position="right" fontSize={11} formatter={(v: any) => v.toFixed(2)} /></Bar></BarChart></ResponsiveContainer></ChartCard>
      </div>

      <Card className="mt-6"><CardHeader title="Performance by cohort" subtitle="Paper Table II" /><CardBody className="overflow-x-auto"><table className="w-full min-w-[620px] text-sm"><thead><tr><Th>Cohort</Th><Th>Accuracy</Th><Th>Precision</Th><Th>Recall</Th><Th>Specificity</Th><Th>F1</Th><Th>ROC-AUC</Th></tr></thead><tbody>{m.cohorts.map((c: any) => <tr key={c.cohort} className="border-t border-line"><td className="py-2 pr-4 font-medium">{c.cohort}</td>{['accuracy', 'precision', 'recall', 'specificity', 'f1'].map((k) => <td key={k} className="pr-4">{c[k].toFixed(2)}</td>)}<td>{c.roc_auc.toFixed(4)}</td></tr>)}</tbody></table></CardBody></Card>

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Card><CardHeader title="Ablation details" subtitle="Paper Table IV" /><CardBody className="overflow-x-auto"><table className="w-full min-w-[480px] text-sm"><thead><tr><Th>Variant</Th><Th>Acc.</Th><Th>Prec.</Th><Th>Recall</Th><Th>F1</Th><Th>AUC</Th></tr></thead><tbody>{m.ablation.map((a: any) => <tr key={a.variant} className="border-t border-line"><td className="py-2 pr-3 font-medium">{a.variant}</td><td className="pr-3">{a.accuracy.toFixed(2)}</td><td className="pr-3">{a.precision.toFixed(2)}</td><td className="pr-3">{a.recall.toFixed(2)}</td><td className="pr-3">{a.f1.toFixed(2)}</td><td>{a.roc_auc.toFixed(4)}</td></tr>)}</tbody></table></CardBody></Card>
        <ChartCard title="Reported global KernelSHAP importances" subtitle="From the research cohort's trained model (PPT) — not computed by this app" icon={<FlaskConical className="h-[18px] w-[18px]" />} action={<Rep />}><HBars data={m.reported_xai_importance.map((r: any) => ({ name: r.feature, value: r.value }))} /><p className="mt-2 text-xs text-muted">{m.reported_xai_note}</p></ChartCard>
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <Card><CardHeader title="Experiment details" icon={<BookOpen className="h-[18px] w-[18px]" />} /><CardBody className="space-y-3 text-xs text-muted">{Object.entries(m.experiment).map(([k, v]: any) => <div key={k}><p className="font-semibold capitalize text-fg">{k}</p><p>{v}</p></div>)}</CardBody></Card>
        <Card><CardHeader title="Model limitations" icon={<AlertTriangle className="h-[18px] w-[18px] text-warn" />} /><CardBody><ul className="space-y-2 text-xs text-muted">{m.limitations.map((l: string, i: number) => <li key={i}>• {l}</li>)}</ul></CardBody></Card>
        <Card><CardHeader title="Points to verify before publication" subtitle="Observations from reading the source documents" icon={<ListChecks className="h-[18px] w-[18px]" />} /><CardBody><ul className="space-y-2 text-xs text-muted">{m.points_to_verify.map((l: string, i: number) => <li key={i}>• {l}</li>)}</ul></CardBody></Card>
      </div>
    </>
  )
}
