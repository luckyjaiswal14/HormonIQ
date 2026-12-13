import { useMutation, useQuery } from '@tanstack/react-query'
import { Download, FileText, Plus } from 'lucide-react'
import { toast } from 'sonner'
import { PatientGate } from '@/components/common'
import { Badge, Button, Card, CardBody, CardHeader, EmptyState, ErrorState, Notice, PageHeader, Skeleton } from '@/components/ui'
import { api, downloadBlob } from '@/lib/api'
import { useInvalidate, useTwin } from '@/lib/queries'
import { useState } from 'react'
import { fmtDate } from '@/lib/utils'

function Body({ pid }: { pid: string }) {
  const inv = useInvalidate(); const twin = useTwin(pid); const [picked, setPicked] = useState<string[]>([])
  const q = useQuery({ queryKey: ['reports', pid], queryFn: () => api<any[]>(`/reports?patient_id=${pid}`) })
  const gen = useMutation({ mutationFn: async () => { const r = await api<any>('/reports/generate', { body: { patient_id: pid, scenario_ids: picked } }); await downloadBlob(`/reports/${r.id}/download`, `hormoniq-report-${r.id.slice(0, 8)}.pdf`); return r }, onSuccess: () => { inv(); toast.success('Report generated and downloaded') }, onError: (e: any) => toast.error('Report failed', { description: e.message }) })
  const scen = twin.data?.scenarios ?? []
  return (
    <>
      <PageHeader title="Health reports" subtitle="Premium PDF report with profile, assays, lifestyle, screening scores, ultrasound summary, model estimate, XAI findings, twin projections, scenario comparison, missing information, limitations and clinician notes." actions={<Button loading={gen.isPending} onClick={() => gen.mutate()}><Plus className="h-4 w-4" />Generate new report</Button>} />
      <Notice tone="warn" className="mb-6" title="Disclaimer included in every report">AI outputs and simulated projections are not medical diagnoses. Demo estimates and synthetic data are explicitly labelled in the PDF.</Notice>
      {scen.length > 0 && <Card className="mb-6"><CardHeader title="Scenarios to include" subtitle="Leave empty to include the baseline and the two most recent interventions" /><CardBody className="flex flex-wrap gap-2">{scen.map((s: any) => <label key={s.id} className="flex cursor-pointer items-center gap-2 rounded-xl border border-line px-3 py-2 text-sm hover:bg-soft"><input type="checkbox" className="accent-brand" checked={picked.includes(s.id)} onChange={() => setPicked((p) => (p.includes(s.id) ? p.filter((x) => x !== s.id) : [...p, s.id]))} />{s.name}</label>)}</CardBody></Card>}
      <Card><CardHeader title="Report history" icon={<FileText className="h-[18px] w-[18px]" />} /><CardBody>{q.isLoading ? <Skeleton className="h-24" /> : q.isError ? <ErrorState error={q.error} retry={() => q.refetch()} /> : !q.data?.length ? <EmptyState title="No reports yet" body="Generate your first report — it downloads immediately and is saved here." /> : <ul className="divide-y divide-line">{q.data.map((r) => <li key={r.id} className="flex items-center justify-between gap-3 py-3"><div><p className="font-medium">{r.title} {r.is_synthetic && <Badge tone="warn">synthetic</Badge>}</p><p className="text-xs text-muted">{fmtDate(r.created_at)} · {(r.size_bytes / 1024).toFixed(0)} KB</p></div><Button size="sm" variant="outline" onClick={() => downloadBlob(`/reports/${r.id}/download`, `hormoniq-report-${r.id.slice(0, 8)}.pdf`).catch((e) => toast.error(e.message))}><Download className="h-4 w-4" />Download</Button></li>)}</ul>}</CardBody></Card>
    </>
  )
}
export default function Reports() { return <PatientGate>{(pid) => <Body pid={pid} />}</PatientGate> }
