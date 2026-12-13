import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery } from '@tanstack/react-query'
import { ArrowDown, ArrowUp, ArrowUpDown, Plus, Search, Users } from 'lucide-react'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { useNavigate } from 'react-router-dom'
import { toast } from 'sonner'
import { z } from 'zod'
import { Badge, Button, Card, CardBody, Dialog, EmptyState, ErrorState, Field, Input, PageHeader, Progress, Select, Skeleton, SyntheticBadge } from '@/components/ui'
import { api } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { usePatient } from '@/lib/patient'
import { useInvalidate } from '@/lib/queries'
import { fmtDate, fmtNum, pct, RISK_LABEL, riskColor, titleCase } from '@/lib/utils'

export default function Patients() {
  const { user } = useAuth(); const { setPatientId } = usePatient(); const nav = useNavigate(); const inv = useInvalidate()
  const [qs, setQs] = useState({ q: '', sort: 'name', order: 'asc', risk: '', diagnosis: '', page: 1 }); const [open, setOpen] = useState(false)
  const params = new URLSearchParams(Object.entries({ ...qs, page_size: 10 }).filter(([, v]) => v !== '' && v != null).map(([k, v]) => [k, String(v)]))
  const q = useQuery({ queryKey: ['patients', 'list', qs], queryFn: () => api<any>(`/patients?${params}`), placeholderData: (p) => p })
  const sortBy = (k: string) => setQs((s) => ({ ...s, sort: k, order: s.sort === k && s.order === 'asc' ? 'desc' : 'asc', page: 1 }))
  const SortH = ({ k, children }: { k: string; children: React.ReactNode }) => <th className="pb-3 pr-4 text-left text-xs font-medium text-muted"><button onClick={() => sortBy(k)} className="inline-flex items-center gap-1 hover:text-fg" aria-label={`Sort by ${k}`}>{children}{qs.sort === k ? (qs.order === 'asc' ? <ArrowUp className="h-3 w-3" /> : <ArrowDown className="h-3 w-3" />) : <ArrowUpDown className="h-3 w-3 opacity-40" />}</button></th>
  const schema = z.object({ full_name: z.string().min(2, 'Name required'), age: z.preprocess((v) => (v === '' ? undefined : Number(v)), z.number().min(10).max(70).optional()) })
  const { register, handleSubmit, reset, formState: { errors } } = useForm<any>({ resolver: zodResolver(schema) as any })
  const create = useMutation({ mutationFn: (v: any) => api<any>('/patients', { body: { full_name: v.full_name, age: v.age } }), onSuccess: (p) => { inv(); toast.success('Patient record created'); setOpen(false); reset(); setPatientId(p.id); nav(`/app/patients/${p.id}`) }, onError: (e: any) => toast.error(e.message) })
  const d = q.data; const admin = user?.role === 'research_admin'
  return (
    <>
      <PageHeader title="Patients" subtitle={admin ? 'De-identified participant records (pseudonymised). No names, dates of birth or free text are shown.' : 'Records you are authorised to view: patients you created or who granted you access.'} actions={!admin && <Button onClick={() => setOpen(true)}><Plus className="h-4 w-4" />New patient</Button>} />
      <Card className="mb-4"><CardBody className="grid gap-3 sm:grid-cols-[1fr_180px_200px]">
        <div className="relative"><Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" /><Input aria-label="Search patients" placeholder={admin ? 'Search pseudonym…' : 'Search name or pseudonym…'} className="pl-9" value={qs.q} onChange={(e) => setQs({ ...qs, q: e.target.value, page: 1 })} /></div>
        <Select aria-label="Filter by risk class" value={qs.risk} onChange={(e) => setQs({ ...qs, risk: e.target.value, page: 1 })}><option value="">All risk classes</option><option value="higher_association">Higher</option><option value="intermediate">Intermediate</option><option value="lower_association">Lower</option><option value="none">No assessment</option></Select>
        <Select aria-label="Filter by diagnosis status" value={qs.diagnosis} onChange={(e) => setQs({ ...qs, diagnosis: e.target.value, page: 1 })}><option value="">Any diagnosis status</option><option value="clinician_diagnosed">Clinician-diagnosed</option><option value="suspected">Suspected</option><option value="no_diagnosis">No diagnosis</option><option value="not_documented">Not documented</option></Select></CardBody></Card>
      {q.isLoading ? <Skeleton className="h-72" /> : q.isError ? <ErrorState error={q.error} retry={() => q.refetch()} /> : !d.items.length ? <EmptyState title="No patients match" icon={<Users className="h-5 w-5" />} body={admin ? 'No de-identified records in scope.' : 'Create a patient record or ask a patient to grant you access (Privacy & Consent).'} /> : (
        <Card><CardBody className="overflow-x-auto"><table className="w-full min-w-[760px] text-sm"><thead><tr><SortH k="name">Patient</SortH><SortH k="risk">Latest model estimate</SortH><SortH k="completeness">Completeness</SortH><th className="pb-3 pr-4 text-left text-xs font-medium text-muted">Diagnosis status</th><SortH k="updated">Updated</SortH></tr></thead>
          <tbody>{d.items.map((p: any) => <tr key={p.id} tabIndex={0} onKeyDown={(e) => e.key === 'Enter' && nav(`/app/patients/${p.id}`)} onClick={() => { setPatientId(p.id); nav(`/app/patients/${p.id}`) }} className="cursor-pointer border-t border-line transition hover:bg-soft">
            <td className="py-3 pr-4"><p className="font-semibold">{p.full_name} {p.is_synthetic && <SyntheticBadge className="ml-1" />}</p><p className="text-xs text-muted">{p.pseudonym}{p.age ? ` · ${p.age}y` : ''}</p></td>
            <td className="pr-4">{p.latest_risk ? <span className="font-semibold" style={{ color: riskColor(p.latest_risk.risk_class) }}>{fmtNum(p.latest_risk.score, 2)} · {RISK_LABEL[p.latest_risk.risk_class]}<span className="ml-1 text-[10px] font-normal text-muted">{p.latest_risk.output_kind === 'demo_estimate' ? '(demo)' : ''}</span></span> : <span className="text-muted">—</span>}</td>
            <td className="pr-4"><div className="flex items-center gap-2"><Progress value={p.completeness} className="w-20" tone={p.completeness > 0.8 ? 'ok' : 'warn'} /><span className="text-xs text-muted">{pct(p.completeness)}</span></div></td>
            <td className="pr-4"><Badge>{titleCase(p.diagnosis_status)}</Badge></td><td className="text-xs text-muted">{fmtDate(p.updated_at)}</td></tr>)}</tbody></table>
          <div className="mt-4 flex items-center justify-between text-xs text-muted"><span>{d.total} patient(s)</span><div className="flex gap-2"><Button size="sm" variant="outline" disabled={qs.page <= 1} onClick={() => setQs({ ...qs, page: qs.page - 1 })}>Previous</Button><Button size="sm" variant="outline" disabled={qs.page * 10 >= d.total} onClick={() => setQs({ ...qs, page: qs.page + 1 })}>Next</Button></div></div></CardBody></Card>)}
      <Dialog open={open} onOpenChange={setOpen} title="New patient record" description="Creates a record you manage. Patients can also create their own account and grant you access."><form onSubmit={handleSubmit((v) => create.mutate(v))} className="space-y-4" noValidate>
        <Field label="Full name" error={errors.full_name?.message as string}><Input {...register('full_name')} autoFocus /></Field><Field label="Age (optional)" error={errors.age?.message as string}><Input type="number" {...register('age')} /></Field>
        <div className="flex justify-end gap-2"><Button type="button" variant="ghost" onClick={() => setOpen(false)}>Cancel</Button><Button type="submit" loading={create.isPending}>Create record</Button></div></form></Dialog>
    </>
  )
}
