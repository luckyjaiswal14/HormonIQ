import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api } from './api'
import { useAuth } from './auth'

export interface PatientRow { id: string; pseudonym: string; full_name: string; is_synthetic: boolean; deidentified: boolean; latest_risk: any; completeness: number; age?: number; diagnosis_status: string; updated_at: string }
interface Ctx { patientId: string | null; setPatientId: (id: string) => void; patients: PatientRow[]; current: PatientRow | undefined; isLoading: boolean; canWrite: boolean }
const PCtx = createContext<Ctx>(null as any)
export const usePatient = () => useContext(PCtx)

export function PatientProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth()
  const [sel, setSel] = useState<string | null>(() => sessionStorage.getItem('hq-patient'))
  const q = useQuery({ queryKey: ['patients', 'all'], queryFn: () => api<{ items: PatientRow[] }>('/patients?page_size=100'), enabled: !!user })
  const patients = q.data?.items ?? []
  const patientId = useMemo(() => (user?.role === 'patient' ? user.patient_id : patients.find((p) => p.id === sel)?.id ?? patients[0]?.id ?? null), [user, patients, sel])
  useEffect(() => { if (patientId) sessionStorage.setItem('hq-patient', patientId) }, [patientId])
  const value: Ctx = { patientId, setPatientId: setSel, patients, current: patients.find((p) => p.id === patientId), isLoading: q.isLoading, canWrite: user?.role !== 'research_admin' }
  return <PCtx.Provider value={value}>{children}</PCtx.Provider>
}
