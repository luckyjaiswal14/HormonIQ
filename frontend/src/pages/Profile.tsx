import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Check, History, Save, UserCog } from 'lucide-react'
import { useEffect } from 'react'
import { Controller, useForm } from 'react-hook-form'
import { toast } from 'sonner'
import { z } from 'zod'
import { PatientGate } from '@/components/common'
import { Badge, Button, Card, CardBody, CardHeader, EmptyState, ErrorState, Field, Input, Notice, PageHeader, Progress, Select, Skeleton, Textarea } from '@/components/ui'
import { api } from '@/lib/api'
import { useInvalidate } from '@/lib/queries'
import { cn, fmtDate, pct, titleCase } from '@/lib/utils'

const n = (min: number, max: number, label: string) => z.preprocess((v) => (v === '' || v == null || Number.isNaN(v) ? undefined : Number(v)), z.number({ error: `${label} must be a number` }).min(min, `${label}: minimum ${min}`).max(max, `${label}: maximum ${max}`).optional())
const schema = z.object({
  full_name: z.string().min(2, 'Name is required'), age: n(10, 70, 'Age'), height_cm: n(100, 230, 'Height'), weight_kg: n(25, 300, 'Weight'), bmi: n(10, 70, 'BMI'),
  waist_hip_ratio: n(0.5, 1.5, 'Waist-to-hip ratio'), bp_systolic: n(60, 260, 'Systolic'), bp_diastolic: n(30, 160, 'Diastolic'), mfg_score: n(0, 36, 'mFG'),
  cycle_regularity: z.preprocess((v) => (v === '' ? undefined : v), z.enum(['regular', 'irregular', 'absent']).optional()), diagnosis_status: z.enum(['not_documented', 'no_diagnosis', 'suspected', 'clinician_diagnosed']),
  medical_history: z.string().max(4000).optional(), symptoms: z.array(z.string()).optional(),
}).refine((v) => !(v.bp_systolic && v.bp_diastolic) || v.bp_diastolic < v.bp_systolic, { path: ['bp_diastolic'], message: 'Diastolic must be lower than systolic' })
const SYMPTOMS = ['acne', 'hirsutism', 'hair thinning', 'fatigue', 'weight gain', 'irregular periods', 'skin darkening', 'mood changes', 'sleep problems', 'pelvic pain']

function Body({ pid }: { pid: string }) {
  const inv = useInvalidate()
  const q = useQuery({ queryKey: ['patient', pid], queryFn: () => api<any>(`/patients/${pid}`) })
  const hist = useQuery({ queryKey: ['profile-history', pid], queryFn: () => api<any[]>(`/patients/${pid}/history`) })
  const { register, handleSubmit, reset, control, formState: { errors, isDirty } } = useForm<any>({ resolver: zodResolver(schema) as any })
  useEffect(() => { if (q.data) reset({ ...q.data, symptoms: q.data.symptoms ?? [], medical_history: q.data.medical_history ?? '', cycle_regularity: q.data.cycle_regularity ?? '' }) }, [q.data, reset])
  const save = useMutation({
    mutationFn: (v: any) => api(`/patients/${pid}`, { method: 'PUT', body: Object.fromEntries(Object.entries(v).filter(([k, x]) => x !== undefined && x !== null && k !== 'id' && !['pseudonym', 'is_synthetic', 'consent_research', 'updated_at', 'created_at', 'deidentified', 'profile_completeness', 'date_of_birth'].includes(k))) }),
    onSuccess: () => { inv(); toast.success('Profile saved') }, onError: (e: any) => toast.error('Could not save', { description: e.message }),
  })
  if (q.isLoading) return <Skeleton className="h-96" />
  if (q.isError) return <ErrorState error={q.error} retry={() => q.refetch()} />
  const pc = q.data.profile_completeness
  return (
    <>
      <PageHeader title="Patient profile" subtitle="Current clinical baseline. Changes are versioned in the profile history and mirrored into your longitudinal clinical record." />
      <div className="grid gap-6 lg:grid-cols-3">
        <form onSubmit={handleSubmit((v) => save.mutate(v))} className="space-y-6 lg:col-span-2" noValidate>
          <Card><CardHeader title="Identity & body measures" icon={<UserCog className="h-[18px] w-[18px]" />} /><CardBody className="grid gap-4 sm:grid-cols-3">
            <Field label="Full name" error={errors.full_name?.message as string} className="sm:col-span-3"><Input {...register('full_name')} /></Field>
            <Field label="Age" unit="years" error={errors.age?.message as string}><Input type="number" inputMode="numeric" {...register('age')} /></Field>
            <Field label="Height" unit="cm" error={errors.height_cm?.message as string}><Input type="number" step="0.1" {...register('height_cm')} /></Field>
            <Field label="Weight" unit="kg" error={errors.weight_kg?.message as string}><Input type="number" step="0.1" {...register('weight_kg')} /></Field>
            <Field label="BMI" unit="kg/m²" help="Computed automatically when height and weight are both provided." error={errors.bmi?.message as string}><Input type="number" step="0.1" {...register('bmi')} /></Field>
            <Field label="Waist-to-hip ratio" error={errors.waist_hip_ratio?.message as string}><Input type="number" step="0.01" {...register('waist_hip_ratio')} /></Field>
            <Field label="mFG score" unit="0–36" help="Modified Ferriman-Gallwey hirsutism score, assessed by a clinician." error={errors.mfg_score?.message as string}><Input type="number" {...register('mfg_score')} /></Field>
            <Field label="Systolic BP" unit="mmHg" error={errors.bp_systolic?.message as string}><Input type="number" {...register('bp_systolic')} /></Field>
            <Field label="Diastolic BP" unit="mmHg" error={errors.bp_diastolic?.message as string}><Input type="number" {...register('bp_diastolic')} /></Field>
            <Field label="Menstrual cycle"><Select {...register('cycle_regularity')}><option value="">Not recorded</option><option value="regular">Regular</option><option value="irregular">Irregular</option><option value="absent">Absent</option></Select></Field>
          </CardBody></Card>
          <Card><CardHeader title="History, symptoms & diagnosis status" /><CardBody className="space-y-4">
            <Field label="Medical history" hint="Free text. Avoid entering other people's information."><Textarea {...register('medical_history')} /></Field>
            <Controller control={control} name="symptoms" render={({ field }) => (
              <fieldset><legend className="mb-2 text-xs font-semibold text-fg/80">Relevant symptoms</legend><div className="flex flex-wrap gap-2">{SYMPTOMS.map((s) => { const on = (field.value ?? []).includes(s); return <button type="button" key={s} aria-pressed={on} onClick={() => field.onChange(on ? field.value.filter((x: string) => x !== s) : [...(field.value ?? []), s])} className={cn('rounded-full border px-3 py-1.5 text-xs font-medium transition', on ? 'border-brand bg-brand/10 text-brand' : 'border-line text-muted hover:bg-soft')}>{on && <Check className="mr-1 inline h-3 w-3" />}{s}</button> })}</div></fieldset>)} />
            <Field label="Existing clinician-documented diagnosis status" hint="Record only what a clinician has documented. This app does not diagnose."><Select {...register('diagnosis_status')}><option value="not_documented">Not documented</option><option value="no_diagnosis">Clinician: no PCOS diagnosis</option><option value="suspected">Clinician: PCOS suspected</option><option value="clinician_diagnosed">Clinician-diagnosed PCOS</option></Select></Field>
          </CardBody></Card>
          <div className="flex items-center gap-3"><Button type="submit" loading={save.isPending} disabled={!isDirty}><Save className="h-4 w-4" />Save changes</Button>{isDirty && <span className="text-xs text-warn">Unsaved changes</span>}</div>
        </form>
        <div className="space-y-6">
          <Card><CardHeader title="Profile completeness" /><CardBody><p className="font-display text-3xl font-extrabold">{pct(pc.fraction)}</p><Progress value={pc.fraction} tone={pc.fraction > 0.8 ? 'ok' : 'warn'} className="mt-2" />
            {pc.missing.length ? <div className="mt-4"><p className="mb-2 text-xs font-semibold text-warn">Missing information</p><div className="flex flex-wrap gap-1.5">{pc.missing.map((m: string) => <Badge key={m} tone="warn">{titleCase(m)}</Badge>)}</div></div> : <Notice tone="info" className="mt-4">All profile fields are filled in.</Notice>}</CardBody></Card>
          <Card><CardHeader title="Profile history" icon={<History className="h-[18px] w-[18px]" />} /><CardBody>
            {hist.isLoading ? <Skeleton className="h-24" /> : hist.data?.length ? <ol className="space-y-3">{hist.data.slice(0, 8).map((h: any) => <li key={h.id} className="border-l-2 border-brand/40 pl-3 text-xs"><p className="font-semibold">{fmtDate(h.at)}</p>{Object.entries(h.changes).map(([k, [a, b]]: any) => <p key={k} className="text-muted">{titleCase(k)}: <s>{String(a ?? '—')}</s> → <b className="text-fg">{String(b ?? '—')}</b></p>)}</li>)}</ol> : <EmptyState title="No changes recorded yet" />}</CardBody></Card>
        </div>
      </div>
    </>
  )
}
export default function Profile() { return <PatientGate>{(pid) => <Body pid={pid} />}</PatientGate> }
