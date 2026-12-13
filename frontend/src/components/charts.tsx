import { Area, AreaChart, Bar, BarChart, CartesianGrid, ComposedChart, Legend, Line, LineChart, ReferenceArea, ResponsiveContainer, Tooltip, XAxis, YAxis, Cell, ReferenceLine } from 'recharts'
import { SERIES } from '@/lib/utils'

const axis = { tick: { fontSize: 11 }, tickLine: false, axisLine: false } as const
export const ChartTooltip = ({ active, payload, label, unit }: any) => {
  if (!active || !payload?.length) return null
  return (
    <div className="rounded-xl border border-line bg-card/95 px-3 py-2 text-xs shadow-xl backdrop-blur">
      <p className="mb-1 font-semibold">{label}</p>
      {payload.filter((p: any) => p.value != null && !String(p.dataKey).includes('__band')).map((p: any) => (
        <p key={p.dataKey} className="flex items-center gap-2"><span className="h-2 w-2 rounded-full" style={{ background: p.color ?? p.stroke }} />{p.name}: <b>{typeof p.value === 'number' ? Math.round(p.value * 1000) / 1000 : p.value}</b>{unit ? ` ${unit}` : ''}</p>
      ))}
    </div>
  )
}

/** Multi-series time trend merged on a shared date axis. series: {name, data:[{date,value}]}[] */
export function TrendChart({ series, unit, height = 260, refLow, refHigh, domain }: { series: { name: string; data: { date: string; value: number }[]; color?: string }[]; unit?: string; height?: number; refLow?: number | null; refHigh?: number | null; domain?: [number | string, number | string] }) {
  const dates = Array.from(new Set(series.flatMap((s) => s.data.map((d) => d.date)))).sort()
  const rows = dates.map((d) => Object.fromEntries([['date', d], ...series.map((s) => [s.name, s.data.find((x) => x.date === d)?.value ?? null])]))
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={rows} margin={{ left: -12, right: 8, top: 8 }}>
        <CartesianGrid vertical={false} strokeDasharray="3 3" /><XAxis dataKey="date" {...axis} tickFormatter={(d) => d.slice(5)} /><YAxis {...axis} domain={domain ?? ['auto', 'auto']} />
        {refLow != null && refHigh != null && <ReferenceArea y1={refLow} y2={refHigh} fill="#16A394" fillOpacity={0.08} stroke="#16A394" strokeOpacity={0.3} strokeDasharray="4 4" label={{ value: 'lab range', fontSize: 10, fill: '#16A394', position: 'insideTopRight' }} />}
        <Tooltip content={<ChartTooltip unit={unit} />} />{series.length > 1 && <Legend wrapperStyle={{ fontSize: 12 }} />}
        {series.map((s, i) => <Line key={s.name} type="monotone" dataKey={s.name} stroke={s.color ?? SERIES[i % SERIES.length]} strokeWidth={2.4} dot={{ r: 3 }} activeDot={{ r: 5 }} connectNulls isAnimationActive />)}
      </LineChart>
    </ResponsiveContainer>
  )
}

/** Digital-twin chart: one variable, several scenarios, each with an assumed uncertainty envelope. history = real saved points. */
export function TwinChart({ scenarios, k, unit, height = 280, history, showBands = true }: { scenarios: { id: string; name: string; kind: string; trajectory: any; color: string }[]; k: string; unit?: string; height?: number; history?: { date: string; value: number }[]; showBands?: boolean }) {
  const maxM = Math.max(...scenarios.map((s) => s.trajectory.months.length - 1))
  const rows = Array.from({ length: maxM + 1 }, (_, m) => {
    const r: any = { month: m }
    scenarios.forEach((s) => {
      const ser = s.trajectory.series[k]; if (m >= ser.mean.length) return
      r[s.id] = ser.mean[m]; if (ser.lo) r[`${s.id}__band`] = [ser.lo[m], ser.hi[m]]
    }); return r
  })
  return (
    <ResponsiveContainer width="100%" height={height}>
      <ComposedChart data={rows} margin={{ left: -8, right: 8, top: 8 }}>
        <CartesianGrid vertical={false} strokeDasharray="3 3" /><XAxis dataKey="month" {...axis} tickFormatter={(m) => `M${m}`} /><YAxis {...axis} domain={['auto', 'auto']} />
        <Tooltip content={<ChartTooltip unit={unit} />} labelFormatter={(m) => `Month ${m}`} />
        {showBands && scenarios.map((s) => <Area key={s.id + 'b'} dataKey={`${s.id}__band`} stroke="none" fill={s.color} fillOpacity={0.1} isAnimationActive={false} legendType="none" name={`${s.name} band`} />)}
        {scenarios.map((s) => <Line key={s.id} dataKey={s.id} name={s.name} stroke={s.color} strokeWidth={2.6} strokeDasharray={s.kind === 'baseline' ? '6 4' : undefined} dot={{ r: 3 }} />)}
        <Legend wrapperStyle={{ fontSize: 12 }} />
        {history?.length ? <ReferenceLine y={history[history.length - 1].value} stroke="#98A2B3" strokeDasharray="2 4" label={{ value: 'last measured', fontSize: 10, fill: '#98A2B3', position: 'insideBottomLeft' }} /> : null}
      </ComposedChart>
    </ResponsiveContainer>
  )
}

export function HBars({ data, height, signed, color }: { data: { name: string; value: number }[]; height?: number; signed?: boolean; color?: string }) {
  return (
    <ResponsiveContainer width="100%" height={height ?? 28 * data.length + 30}>
      <BarChart data={data} layout="vertical" margin={{ left: 10, right: 20 }}>
        <CartesianGrid horizontal={false} strokeDasharray="3 3" /><XAxis type="number" {...axis} /><YAxis type="category" dataKey="name" width={170} {...axis} />
        <Tooltip content={<ChartTooltip />} cursor={{ fill: 'rgb(57 120 246 / .06)' }} />{signed && <ReferenceLine x={0} stroke="#98A2B3" />}
        <Bar dataKey="value" radius={6} isAnimationActive>{data.map((d, i) => <Cell key={i} fill={signed ? (d.value > 0 ? '#E76F7A' : '#16A394') : color ?? '#3978F6'} />)}</Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}

export function MiniArea({ data, color = '#3978F6', height = 44 }: { data: number[]; color?: string; height?: number }) {
  const rows = data.map((v, i) => ({ i, v }))
  return <ResponsiveContainer width="100%" height={height}><AreaChart data={rows}><defs><linearGradient id={`g${color.slice(1)}`} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={color} stopOpacity={0.35} /><stop offset="1" stopColor={color} stopOpacity={0} /></linearGradient></defs>
    <Area dataKey="v" stroke={color} strokeWidth={2} fill={`url(#g${color.slice(1)})`} isAnimationActive /></AreaChart></ResponsiveContainer>
}
