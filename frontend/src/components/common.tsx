import { useQuery } from '@tanstack/react-query'
import { Download, ImageOff } from 'lucide-react'
import { useEffect, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { apiBlob } from '@/lib/api'
import { usePatient } from '@/lib/patient'
import { useAuth } from '@/lib/auth'
import { cn, downloadCsv, riskColor } from '@/lib/utils'
import { Button, Card, CardHeader, EmptyState, Skeleton, Tip } from './ui'

/** Renders children only when a patient is selected; handles loading / empty. */
export function PatientGate({ children }: { children: (pid: string) => ReactNode }) {
  const { patientId, isLoading, patients } = usePatient(); const { user } = useAuth()
  if (isLoading) return <div className="space-y-4"><Skeleton className="h-10 w-1/3" /><Skeleton className="h-64" /></div>
  if (!patientId) return <EmptyState title="No patient available" body={user?.role === 'clinician' ? 'Create a patient record, or ask a patient to grant you access on their Privacy & Consent page.' : 'No accessible patient records.'}
    action={user?.role === 'clinician' ? <Link to="/app/patients"><Button>Go to patients</Button></Link> : undefined} />
  void patients
  return <>{children(patientId)}</>
}

/** Authenticated image (sends the bearer token, then shows a blob URL). */
export function ApiImage({ path, alt, className, pixelated }: { path: string; alt: string; className?: string; pixelated?: boolean }) {
  const q = useQuery({ queryKey: ['img', path], queryFn: () => apiBlob(path), staleTime: 5 * 60_000 })
  const [url, setUrl] = useState<string>()
  useEffect(() => { if (q.data) { const u = URL.createObjectURL(q.data); setUrl(u); return () => URL.revokeObjectURL(u) } }, [q.data])
  if (q.isError) return <div className={cn('grid place-items-center bg-soft text-muted', className)}><ImageOff className="h-6 w-6" /></div>
  if (!url) return <Skeleton className={cn('aspect-square', className)} />
  return <img src={url} alt={alt} className={cn('object-contain', pixelated && '[image-rendering:pixelated]', className)} />
}

export function ChartCard({ title, subtitle, children, csv, csvName, action, icon, className }: { title: string; subtitle?: ReactNode; children: ReactNode; csv?: Record<string, unknown>[]; csvName?: string; action?: ReactNode; icon?: ReactNode; className?: string }) {
  return (
    <Card className={className}>
      <CardHeader title={title} subtitle={subtitle} icon={icon} action={<div className="flex items-center gap-1">{action}{csv && csv.length > 0 && <Tip text="Export the plotted data as CSV"><Button size="icon" variant="ghost" aria-label="Export CSV" onClick={() => downloadCsv(csvName ?? 'data.csv', csv)}><Download className="h-4 w-4" /></Button></Tip>}</div>} />
      <div className="p-5 pt-3">{children}</div>
    </Card>
  )
}

export function RiskGauge({ score, low, high, cls, size = 180 }: { score: number; low?: number; high?: number; cls: string; size?: number }) {
  const r = size / 2 - 14, c = Math.PI * r, col = riskColor(cls)
  return (
    <div className="relative" style={{ width: size, height: size / 2 + 22 }} role="img" aria-label={`Score ${score.toFixed(2)}`}>
      <svg width={size} height={size / 2 + 14} viewBox={`0 0 ${size} ${size / 2 + 14}`}>
        <path d={`M14 ${size / 2} A ${r} ${r} 0 0 1 ${size - 14} ${size / 2}`} fill="none" stroke="currentColor" className="text-soft" strokeWidth="14" strokeLinecap="round" />
        {low != null && high != null && <path d={`M14 ${size / 2} A ${r} ${r} 0 0 1 ${size - 14} ${size / 2}`} fill="none" stroke={col} strokeOpacity=".18" strokeWidth="14" strokeLinecap="round" strokeDasharray={`${(high - low) * c} ${c}`} strokeDashoffset={-low * c} />}
        <path d={`M14 ${size / 2} A ${r} ${r} 0 0 1 ${size - 14} ${size / 2}`} fill="none" stroke={col} strokeWidth="14" strokeLinecap="round" strokeDasharray={`${score * c} ${c}`} style={{ transition: 'stroke-dasharray .8s ease' }} />
      </svg>
      <div className="absolute inset-x-0 bottom-0 text-center"><span className="font-display text-4xl font-extrabold" style={{ color: col }}>{score.toFixed(2)}</span></div>
    </div>
  )
}
export const DemoEstimateNote = ({ kind }: { kind?: string }) => kind === 'trained_model'
  ? <span className="text-xs text-muted">Output of a user-registered trained model.</span>
  : <span className="text-xs font-semibold text-[#b9770e] dark:text-warn">DEMONSTRATION ESTIMATE — fixed-weight demo scorer; not a calibrated probability, not clinically validated.</span>
