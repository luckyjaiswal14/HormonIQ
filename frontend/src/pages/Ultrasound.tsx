import { useMutation } from '@tanstack/react-query'
import { FileImage, FlaskConical, Layers, Loader2, Microscope, ScanLine, Trash2, UploadCloud, Wand2 } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { toast } from 'sonner'
import { ApiImage, PatientGate } from '@/components/common'
import { Badge, Button, Card, CardBody, CardHeader, EmptyState, ErrorState, Field, Input, Notice, PageHeader, Provenance, Skeleton, SyntheticBadge, Tabs, TabsContent, TabsList, TabsTrigger, Textarea } from '@/components/ui'
import { api, apiBlob } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { useInvalidate, useScans } from '@/lib/queries'
import { cn, fmtDate, titleCase } from '@/lib/utils'

const today = () => new Date().toISOString().slice(0, 10)
const MAX_MB = 10

function Uploader({ pid, onUploaded }: { pid: string; onUploaded: (id: string) => void }) {
  const inv = useInvalidate(); const [file, setFile] = useState<File | null>(null); const [preview, setPreview] = useState<string>(); const [drag, setDrag] = useState(false); const [phantom, setPhantom] = useState(false)
  const [f, setF] = useState({ scan_date: today(), afc_left: '', afc_right: '', volume_left_ml: '', volume_right_ml: '', notes: '' }); const [err, setErr] = useState<string>(); const input = useRef<HTMLInputElement>(null)
  const pick = useCallback((x: File | undefined | null, isPhantom = false) => {
    setErr(undefined); if (!x) return; const ext = x.name.split('.').pop()?.toLowerCase()
    if (!['png', 'jpg', 'jpeg', 'dcm'].includes(ext ?? '')) return setErr('Only PNG, JPG/JPEG or DICOM (.dcm) files are accepted.')
    if (x.size > MAX_MB * 1024 * 1024) return setErr(`File is larger than ${MAX_MB} MB.`)
    setFile(x); setPhantom(isPhantom)
  }, [])
  useEffect(() => { if (!file || file.name.endsWith('.dcm')) { setPreview(undefined); return } const u = URL.createObjectURL(file); setPreview(u); return () => URL.revokeObjectURL(u) }, [file])
  const up = useMutation({ mutationFn: () => { const fd = new FormData(); fd.append('patient_id', pid); fd.append('file', file!); fd.append('synthetic_phantom', String(phantom)); Object.entries(f).forEach(([k, v]) => v !== '' && fd.append(k, v)); return api<any>('/ultrasound/upload', { form: fd }) },
    onSuccess: (s) => { inv(); toast.success('Scan uploaded'); setFile(null); onUploaded(s.id) }, onError: (e: any) => setErr(e.message) })
  const getPhantom = async () => { try { const b = await apiBlob(`/demo/phantom?seed=${Math.floor(Math.random() * 900) + 1}&follicles=${8 + Math.floor(Math.random() * 10)}`); pick(new File([b], 'synthetic-phantom.png', { type: 'image/png' }), true) } catch (e: any) { toast.error(e.message) } }
  const num = (k: keyof typeof f, label: string, max: number) => <Field label={label}><Input type="number" min={0} max={max} step="any" value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} /></Field>
  return (
    <Card><CardHeader title="Upload ultrasound" subtitle="PNG, JPG/JPEG or DICOM · up to 10 MB" icon={<UploadCloud className="h-[18px] w-[18px]" />} action={<Provenance kind="lab" />} /><CardBody className="space-y-4">
      <div onDragOver={(e) => { e.preventDefault(); setDrag(true) }} onDragLeave={() => setDrag(false)} onDrop={(e) => { e.preventDefault(); setDrag(false); pick(e.dataTransfer.files[0]) }} onClick={() => input.current?.click()} role="button" tabIndex={0} onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && input.current?.click()} aria-label="Drop an ultrasound image here or press Enter to browse"
        className={cn('grid min-h-[190px] cursor-pointer place-items-center rounded-2xl border-2 border-dashed p-4 text-center transition', drag ? 'border-brand bg-brand/5' : 'border-line hover:border-brand/50 hover:bg-soft')}>
        {preview ? <img src={preview} alt="Selected scan preview" className="max-h-52 rounded-lg" /> : file ? <div className="text-sm"><FileImage className="mx-auto mb-2 h-8 w-8 text-brand" />{file.name}<p className="text-xs text-muted">DICOM preview is generated after upload</p></div> : <div><UploadCloud className="mx-auto mb-2 h-9 w-9 text-brand" /><p className="font-semibold">Drag & drop a scan here</p><p className="text-xs text-muted">or click to browse</p></div>}
        <input ref={input} type="file" accept=".png,.jpg,.jpeg,.dcm,image/png,image/jpeg,application/dicom" hidden onChange={(e) => pick(e.target.files?.[0])} />
      </div>
      {file && <div className="flex items-center justify-between rounded-xl bg-soft px-3 py-2 text-xs"><span className="truncate">{file.name} · {(file.size / 1024).toFixed(0)} KB {phantom && <SyntheticBadge className="ml-2" />}</span><button onClick={() => setFile(null)} aria-label="Remove file" className="text-muted hover:text-alert"><Trash2 className="h-4 w-4" /></button></div>}
      {err && <p role="alert" className="text-sm text-alert">{err}</p>}
      <Button type="button" variant="secondary" size="sm" onClick={getPhantom}><FlaskConical className="h-4 w-4" />No scan? Generate a synthetic phantom image</Button>
      <div className="grid gap-3 sm:grid-cols-2"><Field label="Scan date"><Input type="date" max={today()} value={f.scan_date} onChange={(e) => setF({ ...f, scan_date: e.target.value })} /></Field><div />
        {num('afc_left', 'AFC left (manual)', 100)}{num('afc_right', 'AFC right (manual)', 100)}{num('volume_left_ml', 'Ovarian volume left (mL)', 200)}{num('volume_right_ml', 'Ovarian volume right (mL)', 200)}</div>
      <p className="text-[11px] text-muted">Antral follicle counts and volumes are <b>manual measurements</b> from the sonographer's report. They are optional model inputs; this app does not derive them from the image.</p>
      <Field label="Notes"><Textarea value={f.notes} onChange={(e) => setF({ ...f, notes: e.target.value })} maxLength={1000} /></Field>
      <Button className="w-full" disabled={!file} loading={up.isPending} onClick={() => up.mutate()}><UploadCloud className="h-4 w-4" />Upload scan</Button>
    </CardBody></Card>
  )
}

const STAGES = [['original', 'Original'], ['resized', 'Resized 224×224'], ['bilateral', 'Bilateral filter'], ['clahe', 'CLAHE'], ['overlay', 'Exploratory overlay']] as const

function ScanDetail({ scan }: { scan: any }) {
  const inv = useInvalidate(); const { user } = useAuth(); const a = scan.analysis
  const analyze = useMutation({ mutationFn: () => api<any>(`/ultrasound/${scan.id}/analyze`, { method: 'POST' }), onSuccess: () => { inv(); toast.success('Preprocessing and quality check completed') }, onError: (e: any) => toast.error(e.message) })
  const cam = useMutation({ mutationFn: () => api<any>('/xai/gradcam', { body: { scan_id: scan.id } }) })
  const ro = user?.role === 'research_admin'
  return (
    <Card><CardHeader title={`Scan · ${fmtDate(scan.scan_date)}`} subtitle={`${scan.width}×${scan.height}px · ${scan.file_format.toUpperCase()} · ${(scan.size_bytes / 1024).toFixed(0)} KB · SHA-256 ${scan.sha256.slice(0, 10)}…`} icon={<ScanLine className="h-[18px] w-[18px]" />} action={<div className="flex items-center gap-2">{scan.is_synthetic && <SyntheticBadge />}{!ro && <Button size="sm" loading={analyze.isPending} onClick={() => analyze.mutate()}><Wand2 className="h-4 w-4" />{a ? 'Re-run analysis' : 'Run analysis'}</Button>}</div>} />
      <CardBody className="space-y-5">
        <Tabs defaultValue="original"><TabsList>{STAGES.map(([k, l]) => <TabsTrigger key={k} value={k} disabled={k !== 'original' && !a}>{l}</TabsTrigger>)}</TabsList>
          {STAGES.map(([k, l]) => <TabsContent key={k} value={k}><div className="mx-auto max-w-md overflow-hidden rounded-xl bg-black"><ApiImage path={`/ultrasound/${scan.id}/image?kind=${k}`} alt={`${l} ultrasound`} className="mx-auto max-h-[420px] w-full" /></div>
            {k === 'overlay' && <p className="mt-2 text-xs text-muted">{a?.candidate_regions?.disclaimer}</p>}</TabsContent>)}</Tabs>
        <div className="rounded-xl bg-soft p-3 text-xs"><p className="font-semibold">Manual measurements (clinician-reported)</p><p className="mt-1 text-muted">AFC L/R: {scan.afc_left ?? '—'} / {scan.afc_right ?? '—'} · Volume L/R (mL): {scan.volume_left_ml ?? '—'} / {scan.volume_right_ml ?? '—'}</p>{scan.notes && <p className="mt-1">{scan.notes}</p>}</div>
        {scan.dicom_meta && <div className="rounded-xl bg-soft p-3 text-xs"><p className="font-semibold">DICOM metadata (patient-identifying tags are discarded)</p><p className="mt-1 text-muted">{Object.entries(scan.dicom_meta).map(([k, v]) => `${k}: ${v}`).join(' · ')}</p></div>}
        {!a ? <EmptyState title="Not analysed yet" body="Run the analysis to execute the preprocessing pipeline and quality check." icon={<Layers className="h-5 w-5" />} /> : (<>
          <div className="grid gap-4 md:grid-cols-2">
            <div className="rounded-xl border border-line p-4"><div className="mb-2 flex items-center justify-between"><p className="text-sm font-semibold">Image quality check</p><Badge tone={a.quality.status === 'pass' ? 'ok' : a.quality.status === 'warn' ? 'warn' : 'alert'}>{a.quality.status.toUpperCase()}</Badge></div>
              <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-xs">{Object.entries(a.quality.metrics).map(([k, v]) => <div key={k} className="flex justify-between"><dt className="text-muted">{titleCase(k)}</dt><dd className="font-medium">{String(v)}</dd></div>)}</dl>
              {a.quality.reasons.map((r: string) => <p key={r} className="mt-2 text-xs text-warn">• {r}</p>)}<p className="mt-2 text-[10px] text-muted">Heuristic technical screen — not a clinical image-quality standard.</p></div>
            <div className="rounded-xl border border-line p-4"><p className="mb-2 text-sm font-semibold">Preprocessing pipeline (research methodology)</p>
              <ol className="list-decimal space-y-1 pl-4 text-xs text-muted"><li>Resize to {a.preprocessing.size}×{a.preprocessing.size}</li><li>Gaussian bilateral filter (d={a.preprocessing.bilateral.d}, σ={a.preprocessing.bilateral.sigma_color})</li><li>CLAHE (clip {a.preprocessing.clahe.clip_limit}, tiles {a.preprocessing.clahe.tile_grid.join('×')})</li><li>Normalisation: {a.preprocessing.normalisation}</li></ol>
              <p className="mt-2 text-xs"><Badge tone="ok">Training augmentation not applied at inference</Badge></p></div>
          </div>
          <Notice tone={a.model_status === 'unavailable' ? 'warn' : 'info'} title={`Model inference: ${titleCase(a.model_status)}`}>{a.model_output?.message}<p className="mt-1 text-xs">Overlay candidates (exploratory, unvalidated): <b>{a.candidate_regions?.n_regions}</b> dark round regions — this is <u>not</u> a follicle count.</p></Notice>
          <div className="rounded-xl border border-line p-4"><div className="flex flex-wrap items-center justify-between gap-2"><div><p className="text-sm font-semibold">Grad-CAM++ visual explanation</p><p className="text-xs text-muted">Generated only from a trained CNN checkpoint; never fabricated.</p></div>{!ro && <Button size="sm" variant="outline" loading={cam.isPending} onClick={() => cam.mutate()}><Microscope className="h-4 w-4" />Generate heatmap</Button>}</div>
            {cam.data?.status === 'unavailable' && <Notice tone="warn" className="mt-3" title="Heatmap unavailable">{cam.data.reason}<p className="mt-1 text-xs">{cam.data.how_to_enable}</p></Notice>}
            {cam.data?.status === 'ok' && <div className="mt-3 grid gap-3 sm:grid-cols-3">{[['original_png_b64', 'Original (preprocessed)'], ['heatmap_png_b64', 'Heatmap'], ['overlay_png_b64', 'Overlay']].map(([k, l]) => <figure key={k}><img alt={l} className="rounded-lg" src={`data:image/png;base64,${cam.data[k]}`} /><figcaption className="mt-1 text-center text-xs text-muted">{l}</figcaption></figure>)}</div>}</div>
        </>)}
        <Notice tone="alert" title="Not a diagnosis">An uploaded ultrasound is never diagnostically classified by this application. Only a qualified clinician can interpret an ultrasound.</Notice>
      </CardBody></Card>
  )
}

function Body({ pid }: { pid: string }) {
  const q = useScans(pid); const [sel, setSel] = useState<string>(); const { user } = useAuth()
  useEffect(() => { if (q.data?.length && !q.data.find((s: any) => s.id === sel)) setSel(q.data[0].id) }, [q.data, sel])
  const scan = q.data?.find((s: any) => s.id === sel)
  return (
    <>
      <PageHeader title="Ultrasound workspace" subtitle="Upload, preprocess, quality-check and review transvaginal ultrasound images. Real image processing; no fabricated model output." />
      <div className="grid gap-6 xl:grid-cols-[400px_1fr]">
        <div className="space-y-6">{user?.role !== 'research_admin' && <Uploader pid={pid} onUploaded={setSel} />}
          <Card><CardHeader title="Scan history" subtitle={`${q.data?.length ?? 0} scan(s)`} /><CardBody className="space-y-2">
            {q.isLoading ? <Skeleton className="h-16" /> : q.isError ? <ErrorState error={q.error} /> : !q.data?.length ? <p className="text-sm text-muted">No scans yet.</p> : q.data.map((s: any) => <button key={s.id} onClick={() => setSel(s.id)} className={cn('flex w-full items-center gap-3 rounded-xl border p-2.5 text-left transition', sel === s.id ? 'border-brand bg-brand/5' : 'border-line hover:bg-soft')}>
              <div className="h-12 w-12 shrink-0 overflow-hidden rounded-lg bg-black"><ApiImage path={`/ultrasound/${s.id}/image`} alt="" className="h-12 w-12" /></div>
              <div className="min-w-0 flex-1 text-xs"><p className="font-semibold">{fmtDate(s.scan_date)}</p><p className="text-muted">{s.analysis ? `quality ${s.analysis.quality.status} · ${titleCase(s.analysis.model_status)}` : 'not analysed'}</p></div>{s.is_synthetic && <Badge tone="warn">synthetic</Badge>}</button>)}</CardBody></Card></div>
        <div>{q.isLoading ? <Skeleton className="h-[600px]" /> : scan ? <ScanDetail scan={scan} /> : <EmptyState title="Select or upload a scan" icon={<Loader2 className="h-5 w-5" />} body="Your analysis results will appear here." />}</div>
      </div>
    </>
  )
}
export default function Ultrasound() { return <PatientGate>{(pid) => <Body pid={pid} />}</PatientGate> }
