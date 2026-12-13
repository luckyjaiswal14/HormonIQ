import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Lock, ShieldCheck, UserMinus, UserPlus } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'
import { PatientGate } from '@/components/common'
import { Badge, Button, Card, CardBody, CardHeader, EmptyState, Field, Input, Notice, PageHeader, Skeleton } from '@/components/ui'
import { api } from '@/lib/api'
import { useInvalidate } from '@/lib/queries'
import { fmtDate } from '@/lib/utils'

function Body({ pid }: { pid: string }) {
  const inv = useInvalidate()
  const p = useQuery({ queryKey: ['patient', pid], queryFn: () => api<any>(`/patients/${pid}`) })
  const acc = useQuery({ queryKey: ['access', pid], queryFn: () => api<any[]>(`/patients/${pid}/clinicians`) })
  const consent = useMutation({ mutationFn: (v: boolean) => api(`/patients/${pid}/consent`, { body: { consent_research: v } }), onSuccess: () => { inv(); toast.success('Consent preference saved') }, onError: (e: any) => toast.error(e.message) })
  const { register, handleSubmit, reset, formState: { errors } } = useForm<{ clinician_email: string }>({ resolver: zodResolver(z.object({ clinician_email: z.string().email('Enter a valid e-mail') })) })
  const grant = useMutation({ mutationFn: (v: any) => api(`/patients/${pid}/clinicians`, { body: v }), onSuccess: (r: any) => { inv(); reset(); toast.success(`Access granted to ${r.name}`) }, onError: (e: any) => toast.error(e.message) })
  const revoke = useMutation({ mutationFn: (rid: string) => api(`/patients/${pid}/clinicians/${rid}`, { method: 'DELETE' }), onSuccess: () => { inv(); toast.success('Access revoked') } })
  return (
    <>
      <PageHeader title="Privacy & consent" subtitle="You decide who can see your records. Every access is written to an audit log." />
      <div className="grid gap-6 lg:grid-cols-2">
        <Card><CardHeader title="Who can see my data" icon={<Lock className="h-[18px] w-[18px]" />} /><CardBody className="space-y-4">
          <Notice tone="info">By default only <b>you</b> can see your records. Clinicians see them only if you grant access below. Research administrators only ever see de-identified data, and only if you consent to research use.</Notice>
          <form onSubmit={handleSubmit((v) => grant.mutate(v))} className="flex gap-2" noValidate><div className="flex-1"><Field label="Grant access to a clinician (e-mail)" error={errors.clinician_email?.message}><Input type="email" placeholder="clinician@hospital.org" {...register('clinician_email')} /></Field></div><Button type="submit" className="mt-6" loading={grant.isPending}><UserPlus className="h-4 w-4" />Grant</Button></form>
          {acc.isLoading ? <Skeleton className="h-16" /> : acc.data?.length ? <ul className="space-y-2">{acc.data.map((a) => <li key={a.relationship_id} className="flex items-center justify-between rounded-xl border border-line p-3 text-sm"><div><p className="font-semibold">{a.name}</p><p className="text-xs text-muted">{a.email} · since {fmtDate(a.since)} <Badge>{a.granted_by.replace('_', ' ')}</Badge></p></div><Button size="sm" variant="outline" onClick={() => revoke.mutate(a.relationship_id)}><UserMinus className="h-4 w-4" />Revoke</Button></li>)}</ul> : <EmptyState title="No clinician has access" />}
        </CardBody></Card>
        <Card><CardHeader title="Research consent" icon={<ShieldCheck className="h-[18px] w-[18px]" />} /><CardBody className="space-y-4">
          {p.isLoading ? <Skeleton className="h-24" /> : <><label className="flex cursor-pointer items-start gap-3 rounded-xl border border-line p-4"><input type="checkbox" className="mt-1 h-4 w-4 accent-brand" checked={!!p.data?.consent_research} disabled={consent.isPending} onChange={(e) => consent.mutate(e.target.checked)} /><span className="text-sm"><b>Allow my de-identified data to be included in research aggregates.</b><span className="mt-1 block text-xs text-muted">Optional. Your name, date of birth and free-text notes are never shared. You can withdraw at any time.</span></span></label>
            <p className="text-xs text-muted">Last recorded: {p.data?.consent_research != null ? 'preference saved' : '—'}</p></>}
          <Notice tone="warn" title="What this prototype does not claim">HormonIQ is a university research prototype. It does <b>not</b> claim HIPAA or GDPR compliance, which requires a full organisational and operational programme. Please do not enter real patient data into a deployment that has not been through institutional review.</Notice>
          <div className="space-y-1 text-xs text-muted"><p>• Passwords are stored as salted bcrypt hashes; sessions are signed tokens that are revoked at logout.</p><p>• Ultrasound files are re-encoded (stripping embedded metadata) and stored under random keys; they are served only through authenticated, ownership-checked endpoints.</p><p>• Access is audited: patient views, data writes, report downloads.</p></div></CardBody></Card>
      </div>
    </>
  )
}
export default function Privacy() { return <PatientGate>{(pid) => <Body pid={pid} />}</PatientGate> }
