import { useQuery } from '@tanstack/react-query'
import { Database, ScrollText } from 'lucide-react'
import { useState } from 'react'
import { Badge, Card, CardBody, CardHeader, ErrorState, PageHeader, Select, Skeleton, Stat } from '@/components/ui'
import { api } from '@/lib/api'
import { fmtDate } from '@/lib/utils'

export default function Admin() {
  const [action, setAction] = useState('')
  const agg = useQuery({ queryKey: ['aggregate'], queryFn: () => api<any>('/research/aggregate') })
  const log = useQuery({ queryKey: ['audit', action], queryFn: () => api<any[]>(`/admin/audit?limit=150${action ? `&action=${action}` : ''}`) })
  return (
    <>
      <PageHeader title="Audit & research administration" subtitle="De-identified cohort aggregates and the system audit log." />
      <div className="mb-6 grid grid-cols-2 gap-4 md:grid-cols-4">{agg.isLoading ? Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-24" />) : agg.data && <>
        <Stat label="Participants" value={agg.data.patients} sub={agg.data.scope} icon={<Database className="h-4 w-4" />} /><Stat label="Research consent" value={agg.data.research_consent} /><Stat label="Assessments" value={agg.data.assessments} /><Stat label="Output kinds" value={agg.data.output_kinds.map((k: string) => k.replace('_', ' ')).join(', ') || '—'} /></>}</div>
      {agg.data && <Card className="mb-6"><CardHeader title="Risk-class distribution (all assessments in scope)" /><CardBody className="flex flex-wrap gap-2">{Object.entries(agg.data.risk_class_counts).map(([k, v]: any) => <Badge key={k} tone="brand">{k.replace('_', ' ')}: {v}</Badge>)}<p className="w-full text-xs text-muted">{agg.data.note}</p></CardBody></Card>}
      <Card><CardHeader title="Audit log" icon={<ScrollText className="h-[18px] w-[18px]" />} action={<Select aria-label="Filter action" className="h-9 w-44" value={action} onChange={(e) => setAction(e.target.value)}><option value="">All actions</option><option value="auth">Authentication</option><option value="patient">Patient access</option><option value="health">Data writes</option><option value="report">Reports</option><option value="xai">Explainability</option></Select>} />
        <CardBody className="overflow-x-auto">{log.isLoading ? <Skeleton className="h-48" /> : log.isError ? <ErrorState error={log.error} /> : <table className="w-full min-w-[640px] text-sm"><thead><tr className="text-left text-xs text-muted"><th className="pb-2">When</th><th>Role</th><th>Action</th><th>Resource</th><th>Patient (truncated)</th></tr></thead><tbody>{log.data!.map((a) => <tr key={a.id} className="border-t border-line"><td className="py-1.5 text-xs">{new Date(a.at).toLocaleString()}</td><td className="text-xs capitalize">{a.role?.replace('_', ' ') ?? '—'}</td><td className="font-mono text-xs">{a.action}</td><td className="text-xs text-muted">{a.resource_type ?? '—'}</td><td className="text-xs text-muted">{a.patient ?? '—'}</td></tr>)}</tbody></table>}</CardBody></Card>
    </>
  )
}
