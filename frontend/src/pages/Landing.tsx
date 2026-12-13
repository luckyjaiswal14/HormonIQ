import { useQuery } from '@tanstack/react-query'
import { motion } from 'framer-motion'
import { Activity, ArrowRight, Brain, Cpu, Dna, Eye, FileText, FlaskConical, HeartPulse, Layers, Lock, Moon, ScanLine, ShieldCheck, Sun, Thermometer, Users, Workflow, Zap } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis, Legend } from 'recharts'
import { Badge, Button, Card, Logo, Notice } from '@/components/ui'
import { ChartTooltip } from '@/components/charts'
import { api } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { useTheme } from '@/lib/theme'

const fade = { initial: { opacity: 0, y: 24 }, whileInView: { opacity: 1, y: 0 }, viewport: { once: true, margin: '-60px' }, transition: { duration: 0.6 } }

function TwinHero() {
  const nodes = ['AMH', 'LH', 'FSH', 'T', 'Glu', 'Ins', 'HOMA', 'BMI']
  return (
    <div className="relative mx-auto aspect-square w-full max-w-[480px]" role="img" aria-label="Animated visualization of the eight-dimensional hormonal twin state">
      <div className="absolute inset-0 rounded-full bg-brand/20 blur-3xl" />
      {[0, 1, 2].map((i) => <span key={i} className="absolute inset-[18%] rounded-full border border-cyan2/40 animate-ring" style={{ animationDelay: `${i * 0.9}s` }} />)}
      <svg viewBox="0 0 400 400" className="relative h-full w-full animate-floaty">
        <defs><radialGradient id="orb" cx="50%" cy="40%"><stop offset="0" stopColor="#69D4F2" /><stop offset=".6" stopColor="#3978F6" /><stop offset="1" stopColor="#173B66" /></radialGradient>
          <linearGradient id="body" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#69D4F2" stopOpacity=".9" /><stop offset="1" stopColor="#3978F6" stopOpacity=".15" /></linearGradient></defs>
        <circle cx="200" cy="200" r="150" fill="none" stroke="#3978F6" strokeOpacity=".25" strokeDasharray="3 7" />
        <circle cx="200" cy="200" r="105" fill="none" stroke="#69D4F2" strokeOpacity=".25" />
        <g fill="none" stroke="url(#body)" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
          <circle cx="200" cy="138" r="21" /><path d="M200 160 C170 165 158 188 156 220 L152 280 M200 160 C230 165 242 188 244 220 L248 280 M176 215 C174 250 178 275 182 318 M224 215 C226 250 222 275 218 318 M176 215 Q200 232 224 215" />
          <path d="M184 205 q16 14 32 0" strokeOpacity=".5" />
        </g>
        <circle cx="200" cy="232" r="13" fill="url(#orb)"><animate attributeName="r" values="11;15;11" dur="3s" repeatCount="indefinite" /></circle>
        <circle cx="200" cy="232" r="26" fill="none" stroke="#69D4F2" strokeOpacity=".5"><animate attributeName="r" values="14;34" dur="3s" repeatCount="indefinite" /><animate attributeName="stroke-opacity" values=".6;0" dur="3s" repeatCount="indefinite" /></circle>
      </svg>
      <motion.div className="absolute inset-0" animate={{ rotate: 360 }} transition={{ repeat: Infinity, duration: 48, ease: 'linear' }}>
        {nodes.map((n, i) => { const a = (i / nodes.length) * Math.PI * 2; return (
          <motion.div key={n} className="absolute left-1/2 top-1/2" style={{ transform: `translate(${Math.cos(a) * 190 - 22}px, ${Math.sin(a) * 190 - 14}px)` }}>
            <motion.span animate={{ rotate: -360 }} transition={{ repeat: Infinity, duration: 48, ease: 'linear' }} className="glass block rounded-full px-2.5 py-1 text-[11px] font-bold text-brand shadow-card">{n}</motion.span></motion.div>) })}
      </motion.div>
    </div>
  )
}

function TwinPreview() {
  const [gl, setGl] = useState(-30); const [pa, setPa] = useState(1000)
  const q = useQuery({ queryKey: ['twin-preview', gl, pa], queryFn: () => api<any>(`/public/twin-preview?glycemic_load_change_pct=${gl}&activity_delta_met_min=${pa}`, { auth: false }), placeholderData: (p) => p })
  const rows = q.data?.baseline.months.map((m: number) => ({ month: m, 'Baseline: insulin': q.data.baseline.series.insulin.mean[m], 'Scenario: insulin': q.data.scenario.series.insulin.mean[m], 'Baseline: HOMA-IR': q.data.baseline.series.homa_ir.mean[m], 'Scenario: HOMA-IR': q.data.scenario.series.homa_ir.mean[m] }))
  const end = q.data?.scenario.series
  return (
    <Card className="overflow-hidden">
      <div className="grid lg:grid-cols-[320px_1fr]">
        <div className="space-y-6 border-b border-line bg-soft/60 p-6 lg:border-b-0 lg:border-r">
          <div><Badge tone="warn"><FlaskConical className="h-3 w-3" />Illustrative synthetic state</Badge><p className="mt-2 text-xs text-muted">Runs the real deterministic twin engine on a made-up example (insulin 17 µIU/mL, BMI 28.5). Not a person, not a prediction.</p></div>
          <label className="block text-sm font-semibold">Glycemic load change: <span className="text-brand">{gl}%</span><input type="range" min={-60} max={30} step={5} value={gl} onChange={(e) => setGl(+e.target.value)} className="mt-2 w-full accent-brand" aria-label="Glycemic load change percent" /></label>
          <label className="block text-sm font-semibold">Added activity: <span className="text-brand">+{pa} MET-min/wk</span><input type="range" min={0} max={3000} step={250} value={pa} onChange={(e) => setPa(+e.target.value)} className="mt-2 w-full accent-brand" aria-label="Added physical activity" /></label>
          {end && <div className="grid grid-cols-2 gap-2 text-center text-xs">
            {[['Insulin', 'insulin'], ['HOMA-IR', 'homa_ir'], ['BMI', 'bmi'], ['Testosterone', 'testosterone']].map(([l, k]) => { const s = end[k].mean; const d = (s[s.length - 1] / s[0] - 1) * 100; return (
              <div key={k} className="rounded-xl bg-card p-2.5 shadow-card"><p className="text-muted">{l} @6mo</p><p className={`font-display text-lg font-bold ${d < 0 ? 'text-ok' : 'text-fg'}`}>{d > 0 ? '+' : ''}{d.toFixed(1)}%</p></div>) })}</div>}
        </div>
        <div className="p-6">
          <p className="mb-2 text-sm font-semibold">Six-month projection · baseline vs intervention</p>
          <div className="h-64">{rows && <ResponsiveContainer><LineChart data={rows} margin={{ left: -10, right: 8 }}><CartesianGrid vertical={false} strokeDasharray="3 3" /><XAxis dataKey="month" tickFormatter={(m) => `M${m}`} tickLine={false} axisLine={false} tick={{ fontSize: 11 }} /><YAxis tickLine={false} axisLine={false} tick={{ fontSize: 11 }} domain={['auto', 'auto']} /><Tooltip content={<ChartTooltip />} /><Legend wrapperStyle={{ fontSize: 11 }} />
            <Line dataKey="Baseline: insulin" stroke="#98A2B3" strokeDasharray="5 4" dot={false} strokeWidth={2} /><Line dataKey="Scenario: insulin" stroke="#3978F6" strokeWidth={2.6} dot={false} />
            <Line dataKey="Baseline: HOMA-IR" stroke="#E8A33A" strokeDasharray="5 4" dot={false} strokeWidth={2} /><Line dataKey="Scenario: HOMA-IR" stroke="#16A394" strokeWidth={2.6} dot={false} /></LineChart></ResponsiveContainer>}</div>
          <p className="mt-2 text-[11px] text-muted">RESEARCH-MODEL PROJECTION from a transparent baseline engine with illustrative coefficients — not a guaranteed biological response.</p>
        </div>
      </div>
    </Card>
  )
}

const domains = [['Clinical', HeartPulse, 'Age, BMI, waist-hip ratio, blood pressure, cycle regularity, mFG score'], ['Hormonal', FlaskConical, 'AMH, LH, FSH, testosterone, glucose, insulin, HOMA-IR, SHBG, DHEA-S, lipids'], ['Lifestyle', Activity, 'Calories, glycemic load, fiber, MET-min/week, sleep, hydration, adherence'], ['Psychological', Brain, 'GAD-7, PHQ-8 and PSS screening scores with supportive framing'], ['Ultrasound', ScanLine, 'Transvaginal ultrasound with 224×224 bilateral + CLAHE preprocessing']] as const

export default function Landing() {
  const { user } = useAuth(); const { dark, toggle } = useTheme()
  return (
    <div className="min-h-screen bg-bg">
      <header className="sticky top-0 z-40 border-b border-line/60 bg-bg/75 backdrop-blur-xl">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-5 py-3">
          <Link to="/" className="flex items-center gap-2.5"><Logo /><span className="font-display text-lg font-bold">Hormon<span className="text-brand">IQ</span></span></Link>
          <nav className="hidden items-center gap-7 text-sm font-medium text-muted md:flex" aria-label="Sections">{[['Problem', '#problem'], ['Solution', '#solution'], ['Twin', '#twin'], ['Research', '#research'], ['Privacy', '#privacy']].map(([l, h]) => <a key={h} href={h} className="hover:text-fg">{l}</a>)}</nav>
          <div className="flex items-center gap-2"><button onClick={toggle} className="rounded-xl p-2.5 text-muted hover:bg-soft" aria-label="Toggle dark mode">{dark ? <Sun className="h-[18px] w-[18px]" /> : <Moon className="h-[18px] w-[18px]" />}</button>
            {user ? <Link to="/app"><Button size="sm">Open app</Button></Link> : <><Link to="/login" className="hidden sm:block"><Button variant="ghost" size="sm">Log in</Button></Link><Link to="/signup"><Button size="sm">Sign up</Button></Link></>}</div>
        </div>
      </header>

      <section className="relative overflow-hidden bg-navy text-white">
        <div className="absolute inset-0 grid-bg opacity-30" /><div className="absolute -left-40 top-0 h-[500px] w-[500px] rounded-full bg-brand/25 blur-[120px]" />
        <div className="relative mx-auto grid max-w-7xl items-center gap-10 px-5 py-16 lg:grid-cols-2 lg:py-24">
          <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.7 }}>
            <Badge tone="brand" className="bg-white/10 text-cyan2"><Zap className="h-3 w-3" />University research prototype · explainable multimodal AI</Badge>
            <h1 className="mt-5 font-display text-5xl font-extrabold leading-[1.05] sm:text-6xl">Hormon<span className="bg-gradient-to-r from-brand to-cyan2 bg-clip-text text-transparent">IQ</span></h1>
            <p className="mt-3 text-xl font-medium text-slate-200">Understand Your Hormonal Health. Simulate Your Future. Make Informed Decisions.</p>
            <p className="mt-5 max-w-xl text-slate-300">An Explainable-AI-Driven Digital Hormonal Twin framework for early risk estimation and personalised preventive management of Polycystic Ovary Syndrome using multimodal learning.</p>
            <div className="mt-8 flex flex-wrap gap-3"><Link to={user ? '/app' : '/signup'}><Button size="lg">Start Your Health Intelligence Journey<ArrowRight className="h-4 w-4" /></Button></Link>
              <Link to="/login"><Button size="lg" variant="outline" className="border-white/20 bg-white/5 text-white hover:bg-white/10"><FlaskConical className="h-4 w-4" />Try the synthetic demo</Button></Link></div>
            <p className="mt-6 text-xs text-slate-400">Not a medical device. Does not diagnose PCOS or replace a clinician.</p>
          </motion.div>
          <TwinHero />
        </div>
      </section>

      <section id="problem" className="mx-auto max-w-7xl px-5 py-20">
        <motion.div {...fade} className="grid gap-10 lg:grid-cols-2">
          <div><Badge tone="alert">The research problem</Badge><h2 className="mt-3 text-3xl font-bold sm:text-4xl">PCOS is common, heterogeneous — and often found late.</h2>
            <p className="mt-4 text-muted">PCOS is reported to affect roughly 8–13% of women of reproductive age, with up to 70% remaining undiagnosed. It is linked to infertility, type 2 diabetes, cardiovascular disease, anxiety and depression, and diagnosis rests on the Rotterdam criteria: ovulatory dysfunction, hyperandrogenism, and polycystic ovarian morphology.</p></div>
          <div className="grid gap-3 sm:grid-cols-2">{[['Reactive care', 'Assessment usually starts after symptoms appear.'], ['Single-modality AI', 'Image-only or tabular-only models miss complementary evidence.'], ['Static snapshots', 'No continuous, individual view of how hormones respond to lifestyle.'], ['Black-box opacity', 'High accuracy without rationale erodes clinician trust.']].map(([t, b]) => <Card key={t} className="p-4"><p className="font-semibold">{t}</p><p className="mt-1 text-sm text-muted">{b}</p></Card>)}</div>
        </motion.div>
      </section>

      <section id="solution" className="bg-soft/60 py-20"><div className="mx-auto max-w-7xl px-5">
        <motion.div {...fade} className="max-w-3xl"><Badge tone="brand">Proposed solution</Badge><h2 className="mt-3 text-3xl font-bold sm:text-4xl">Five data domains. One explainable, simulatable patient proxy.</h2></motion.div>
        <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-5">{domains.map(([t, I, b], i) => <motion.div key={t} {...fade} transition={{ duration: 0.5, delay: i * 0.07 }}><Card className="h-full p-5 transition hover:-translate-y-1 hover:shadow-glow"><div className="grid h-11 w-11 place-items-center rounded-xl bg-brand/10 text-brand"><I className="h-5 w-5" /></div><p className="mt-4 font-display font-bold">{t}</p><p className="mt-1 text-sm text-muted">{b}</p></Card></motion.div>)}</div>

        <motion.div {...fade} className="mt-16"><h3 className="text-xl font-bold">Multimodal AI architecture</h3>
          <div className="mt-5 flex flex-wrap items-stretch gap-2 text-sm">{['Data ingestion', 'Preprocessing (KNN k=5 · Yeo-Johnson · Z-score · CLAHE)', 'Parallel encoders (tabular 128-D · ResNet-50 2048-D)', 'Cross-attention fusion (Q=tabular, K/V=image)', 'Risk head', 'Digital Twin (GRU state-space)', 'XAI (SHAP · LIME · Grad-CAM++)', 'Clinical dashboard'].map((s, i, a) => (
            <div key={s} className="flex items-center gap-2"><div className="rounded-xl border border-line bg-card px-3 py-2.5 shadow-card"><span className="mr-2 font-display font-bold text-brand">{i + 1}</span>{s}</div>{i < a.length - 1 && <ArrowRight className="h-4 w-4 text-muted" />}</div>))}</div>
          <p className="mt-3 text-sm text-muted">Attention(Q,K,V) = softmax(QKᵀ/√d<sub>k</sub>)V · gated residual fusion · S<sub>t+1</sub> = f(S<sub>t</sub>, U<sub>t</sub>, z<sub>fused</sub>; θ) + ε</p></motion.div>
      </div></section>

      <section className="mx-auto max-w-7xl px-5 py-20"><div className="grid gap-5 md:grid-cols-3">
        {[[Eye, 'Explainable AI at three levels', 'Global KernelSHAP, local SHAP/LIME rationales, and Grad-CAM++ heatmaps — generated from the actual model, and honestly unavailable when no trained CNN exists.'], [Dna, 'Digital Hormonal Twin', 'An 8-D state vector (AMH, LH, FSH, testosterone, glucose, insulin, HOMA-IR, BMI) driven by a 5-D lifestyle control vector, forecast over 1, 3 and 6 months.'], [Users, 'Clinician-centred CDSS', 'Patient-provided, laboratory, model-derived, simulated and clinician-entered information are always visibly separated.']].map(([I, t, b]: any) => <motion.div key={t} {...fade}><Card className="h-full p-6"><I className="h-6 w-6 text-brand" /><h3 className="mt-4 text-lg font-bold">{t}</h3><p className="mt-2 text-sm text-muted">{b}</p></Card></motion.div>)}</div></section>

      <section id="twin" className="bg-soft/60 py-20"><div className="mx-auto max-w-7xl px-5"><motion.div {...fade}><Badge tone="warn">Interactive preview</Badge><h2 className="mb-2 mt-3 text-3xl font-bold sm:text-4xl">Try a what-if scenario</h2><p className="mb-8 max-w-2xl text-muted">The research scenario: 30% glycemic-load reduction plus more physical activity. Move the sliders and watch the transparent baseline engine respond.</p><TwinPreview /></motion.div></div></section>

      <section id="research" className="mx-auto max-w-7xl px-5 py-20"><motion.div {...fade}>
        <Badge tone="violet">Research metrics — reported by the authors</Badge><h2 className="mt-3 text-3xl font-bold sm:text-4xl">Reported experimental results</h2>
        <Notice tone="warn" className="mt-4 max-w-3xl" title="Not independently verified">These figures are reported in the project's research paper draft and presentation. This application ships no trained model and has not reproduced or clinically validated them.</Notice>
        <div className="mt-6 grid grid-cols-2 gap-4 md:grid-cols-5">{[['92.65%', 'Test accuracy'], ['93.20%', 'Sensitivity'], ['92.10%', 'Specificity'], ['92.65%', 'F1-score'], ['0.9620', 'ROC-AUC']].map(([v, l]) => <Card key={l} className="p-5 text-center"><p className="font-display text-3xl font-extrabold text-brand">{v}</p><p className="mt-1 text-xs text-muted">{l}</p><p className="mt-2 text-[10px] font-semibold uppercase tracking-wide text-warn">reported</p></Card>)}</div>
        <Link to="/login" className="mt-4 inline-flex items-center gap-1 text-sm font-semibold text-brand">See ablation, comparison and limitations <ArrowRight className="h-4 w-4" /></Link></motion.div></section>

      <section className="bg-soft/60 py-20"><div className="mx-auto max-w-7xl px-5"><h2 className="text-3xl font-bold">How it works</h2>
        <div className="mt-8 grid gap-4 md:grid-cols-4">{[[ClipboardIcon, 'Enter your data', 'Guided five-step wizard with units, ranges and autosave.'], [Cpu, 'Run an assessment', 'The active model scores your data and reports missing inputs.'], [Eye, 'See why', 'SHAP and LIME show what contributed — and what limits the result.'], [Workflow, 'Simulate', 'Initialise your twin and compare lifestyle scenarios over six months.']].map(([I, t, b]: any, i) => <Card key={t} className="relative p-5"><span className="absolute right-4 top-3 font-display text-4xl font-extrabold text-soft">{i + 1}</span><I className="h-6 w-6 text-brand" /><p className="mt-3 font-bold">{t}</p><p className="mt-1 text-sm text-muted">{b}</p></Card>)}</div></div></section>

      <section id="privacy" className="mx-auto max-w-7xl px-5 py-20"><h2 className="text-3xl font-bold">Privacy and safety</h2>
        <div className="mt-8 grid gap-4 md:grid-cols-3">{[[Lock, 'Data isolation', 'Patients see only their own records. Clinicians see only patients who granted access. Research admins see de-identified data. Every access is audit-logged.'], [ShieldCheck, 'Honest by design', 'Untrained models are labelled demonstration estimates. Missing data is shown, never silently invented. Heatmaps are never fabricated.'], [Thermometer, 'Clinical boundaries', 'No diagnoses, no medication advice. Outputs support — never replace — a gynaecologist or endocrinologist.']].map(([I, t, b]: any) => <Card key={t} className="p-6"><I className="h-6 w-6 text-ok" /><h3 className="mt-3 font-bold">{t}</h3><p className="mt-2 text-sm text-muted">{b}</p></Card>)}</div>
        <p className="mt-4 text-xs text-muted">This prototype makes no HIPAA or GDPR compliance claim. Use only synthetic or properly consented, de-identified research data.</p></section>

      <section className="px-5 pb-20"><div className="relative mx-auto max-w-5xl overflow-hidden rounded-3xl bg-navy p-10 text-center text-white sm:p-16"><div className="absolute inset-0 grid-bg opacity-30" /><div className="absolute -right-20 -top-20 h-72 w-72 rounded-full bg-brand/40 blur-3xl" />
        <h2 className="relative text-3xl font-extrabold sm:text-4xl">Start Your Health Intelligence Journey</h2><p className="relative mx-auto mt-3 max-w-xl text-slate-300">Create an account, or explore instantly with clearly labelled synthetic demo patients.</p>
        <div className="relative mt-8 flex flex-wrap justify-center gap-3"><Link to="/signup"><Button size="lg">Create account</Button></Link><Link to="/login"><Button size="lg" variant="outline" className="border-white/25 bg-white/5 text-white hover:bg-white/10">Log in / demo</Button></Link></div></div></section>

      <footer className="border-t border-line px-5 py-8 text-center text-xs text-muted"><Layers className="mx-auto mb-2 h-4 w-4" />HormonIQ · University research and education project · <FileText className="inline h-3 w-3" /> Not a medical device · Outputs are not diagnoses</footer>
    </div>
  )
}
function ClipboardIcon(p: any) { return <Activity {...p} /> }
