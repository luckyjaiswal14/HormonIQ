import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'
import { api, downloadBlob } from './api'

export const useSummary = (pid: string | null) => useQuery({ queryKey: ['summary', pid], queryFn: () => api<any>(`/patients/${pid}/summary`), enabled: !!pid })
export const useAnalytics = (pid: string | null, start?: string, end?: string) => useQuery({ queryKey: ['analytics', pid, start, end], queryFn: () => api<any>(`/analytics/${pid}?${start ? `start=${start}&` : ''}${end ? `end=${end}` : ''}`), enabled: !!pid })
export const useRiskHistory = (pid: string | null) => useQuery({ queryKey: ['risk-history', pid], queryFn: () => api<any[]>(`/prediction/history/${pid}`), enabled: !!pid })
export const useTwin = (pid: string | null) => useQuery({ queryKey: ['twin', pid], queryFn: () => api<any>(`/digital-twin/${pid}`), enabled: !!pid })
export const useScans = (pid: string | null) => useQuery({ queryKey: ['scans', pid], queryFn: () => api<any[]>(`/ultrasound?patient_id=${pid}`), enabled: !!pid })
export const useHistory = (pid: string | null) => useQuery({ queryKey: ['history', pid], queryFn: () => api<any>(`/health/history/${pid}`), enabled: !!pid })

/** Invalidate everything derived from a patient's data after a write. */
export function useInvalidate() {
  const qc = useQueryClient()
  return () => qc.invalidateQueries()
}

export function useRunRisk(pid: string | null, onDone?: (r: any) => void) {
  const inv = useInvalidate()
  return useMutation({
    mutationFn: () => api<any>('/prediction/pcos-risk', { body: { patient_id: pid } }),
    onSuccess: (r) => { inv(); toast.success('Risk assessment saved', { description: r.output_kind === 'demo_estimate' ? 'Labelled as a demonstration estimate.' : undefined }); onDone?.(r) },
    onError: (e: any) => toast.error('Could not run assessment', { description: e.message }),
  })
}

export function useGenerateReport(pid: string | null) {
  const inv = useInvalidate()
  return useMutation({
    mutationFn: async () => { const r = await api<any>('/reports/generate', { body: { patient_id: pid } }); await downloadBlob(`/reports/${r.id}/download`, `hormoniq-report-${r.id.slice(0, 8)}.pdf`); return r },
    onSuccess: () => { inv(); toast.success('Report generated and downloaded') },
    onError: (e: any) => toast.error('Report failed', { description: e.message }),
  })
}
