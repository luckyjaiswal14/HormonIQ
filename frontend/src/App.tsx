import { lazy, Suspense, type ReactNode } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import Layout from './components/Layout'
import { Skeleton, Spinner } from './components/ui'
import { useAuth, type Role } from './lib/auth'

const Landing = lazy(() => import('./pages/Landing'))
const Login = lazy(() => import('./pages/Auth').then((m) => ({ default: m.Login })))
const Signup = lazy(() => import('./pages/Auth').then((m) => ({ default: m.Signup })))
const Forgot = lazy(() => import('./pages/Auth').then((m) => ({ default: m.Forgot })))
const Reset = lazy(() => import('./pages/Auth').then((m) => ({ default: m.Reset })))
const Dashboard = lazy(() => import('./pages/Dashboard'))
const Profile = lazy(() => import('./pages/Profile'))
const DataEntry = lazy(() => import('./pages/DataEntry'))
const Ultrasound = lazy(() => import('./pages/Ultrasound'))
const Risk = lazy(() => import('./pages/Risk'))
const Twin = lazy(() => import('./pages/Twin'))
const XAI = lazy(() => import('./pages/XAI'))
const Cdss = lazy(() => import('./pages/Cdss'))
const Analytics = lazy(() => import('./pages/Analytics'))
const Research = lazy(() => import('./pages/Research'))
const Patients = lazy(() => import('./pages/Patients'))
const Reports = lazy(() => import('./pages/Reports'))
const Privacy = lazy(() => import('./pages/Privacy'))
const Admin = lazy(() => import('./pages/Admin'))

function Protected({ children, roles }: { children: ReactNode; roles?: Role[] }) {
  const { user, loading } = useAuth(); const loc = useLocation()
  if (loading) return <div className="grid min-h-screen place-items-center"><Spinner className="h-8 w-8" /></div>
  if (!user) return <Navigate to="/login" state={{ from: loc.pathname }} replace />
  if (roles && !roles.includes(user.role)) return <Navigate to="/app" replace />
  return <>{children}</>
}
const Fallback = () => <div className="space-y-4 p-2"><Skeleton className="h-9 w-1/3" /><Skeleton className="h-48" /><Skeleton className="h-48" /></div>

export default function App() {
  return (
    <Suspense fallback={<div className="grid min-h-screen place-items-center"><Spinner className="h-8 w-8" /></div>}>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/login" element={<Login />} /><Route path="/signup" element={<Signup />} />
        <Route path="/forgot-password" element={<Forgot />} /><Route path="/reset-password" element={<Reset />} />
        <Route path="/app" element={<Protected><Layout /></Protected>}>
          <Route index element={<Suspense fallback={<Fallback />}><Dashboard /></Suspense>} />
          <Route path="patients" element={<Protected roles={['clinician', 'research_admin']}><Suspense fallback={<Fallback />}><Patients /></Suspense></Protected>} />
          <Route path="patients/:id" element={<Protected roles={['clinician', 'research_admin']}><Suspense fallback={<Fallback />}><Cdss /></Suspense></Protected>} />
          <Route path="cdss" element={<Protected roles={['clinician']}><Suspense fallback={<Fallback />}><Cdss /></Suspense></Protected>} />
          <Route path="profile" element={<Protected roles={['patient', 'clinician']}><Suspense fallback={<Fallback />}><Profile /></Suspense></Protected>} />
          <Route path="data" element={<Protected roles={['patient', 'clinician']}><Suspense fallback={<Fallback />}><DataEntry /></Suspense></Protected>} />
          <Route path="ultrasound" element={<Suspense fallback={<Fallback />}><Ultrasound /></Suspense>} />
          <Route path="risk" element={<Suspense fallback={<Fallback />}><Risk /></Suspense>} />
          <Route path="twin" element={<Suspense fallback={<Fallback />}><Twin /></Suspense>} />
          <Route path="xai" element={<Suspense fallback={<Fallback />}><XAI /></Suspense>} />
          <Route path="analytics" element={<Suspense fallback={<Fallback />}><Analytics /></Suspense>} />
          <Route path="reports" element={<Protected roles={['patient', 'clinician']}><Suspense fallback={<Fallback />}><Reports /></Suspense></Protected>} />
          <Route path="research" element={<Suspense fallback={<Fallback />}><Research /></Suspense>} />
          <Route path="privacy" element={<Protected roles={['patient']}><Suspense fallback={<Fallback />}><Privacy /></Suspense></Protected>} />
          <Route path="admin" element={<Protected roles={['research_admin']}><Suspense fallback={<Fallback />}><Admin /></Suspense></Protected>} />
          <Route path="*" element={<Navigate to="/app" replace />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Suspense>
  )
}
