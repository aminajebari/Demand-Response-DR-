import { useState } from "react";
import { Link } from "react-router-dom";
import {
  Bar, BarChart, CartesianGrid, Cell, Line, LineChart, ReferenceLine, ResponsiveContainer, Scatter, ScatterChart,
  Tooltip, XAxis, YAxis, ZAxis,
} from "recharts";
import { Play } from "lucide-react";
import { api } from "../services/api";
import { useApi } from "../hooks/useApi";
import { Badge, Button, Card, ChartTooltip, ErrorState, Field, Loading, Note, PageHeader, axisProps, inputCls } from "../components/ui";
import { C, FEATURE_LABELS, SERIES, fmt, pct, titleCase } from "../lib/format";
import type { Segmentation as Seg } from "../types";

function zColor(z: number) {
  // diverging: orange (low) – grey midpoint – blue (high)
  const a = Math.min(1, Math.abs(z) / 2.5);
  return z >= 0 ? `rgba(37,125,224,${0.08 + 0.6 * a})` : `rgba(244,114,48,${0.08 + 0.6 * a})`;
}

export default function Segmentation() {
  const seg = useApi(() => api.segmentation());
  const [kMode, setKMode] = useState<string>("auto");
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState<string | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [data, setData] = useState<Seg | null>(null);
  const s = data ?? seg.data;

  async function run() {
    setRunning(true);
    setRunError(null);
    try {
      setData(await api.runSegmentation(kMode === "auto" ? { k: null } : { k: Number(kMode) }));
      setSelected(null);
    } catch (e) {
      setRunError((e as Error).message);
    } finally {
      setRunning(false);
    }
  }

  if (seg.loading && !s) return <Loading />;
  if (!s) return <ErrorState message={seg.error ?? "No segmentation"} onRetry={seg.reload} />;
  const colorOf = (label: string) => SERIES[s.profiles.findIndex((p) => p.label === label) % SERIES.length];
  const barData = s.profiles.map((p) => ({ ...p, flex_pct: 100 * p.avg_flex_share, peak_pct: 100 * p.avg_peak_share }));
  const rows = s.assignments.filter((a) => !selected || a.segment === selected);

  return (
    <div>
      <PageHeader
        title="Consumer segmentation"
        subtitle="K-Means clustering on 9 standardised load-shape features. Segment names are derived from cluster centroids — no customer is labelled by hand."
        actions={
          <>
            <Field label="Number of clusters (k)">
              <select aria-label="Number of clusters" className={inputCls + " w-44!"} value={kMode} onChange={(e) => setKMode(e.target.value)}>
                <option value="auto">Automatic (silhouette)</option>
                {[2, 3, 4, 5, 6, 7, 8].map((k) => <option key={k} value={k}>k = {k}</option>)}
              </select>
            </Field>
            <Button onClick={run} disabled={running} className="mt-5"><Play className="h-4 w-4" />{running ? "Running…" : "Run clustering"}</Button>
          </>
        }
      />
      {runError && <div className="mb-4"><ErrorState message={runError} /></div>}

      <div className="grid gap-6 xl:grid-cols-3">
        <Card title="Model selection" subtitle={`Selected k = ${s.k} (${s.k_selection}); silhouette ${fmt(s.silhouette, 3)}`}>
          <ResponsiveContainer width="100%" height={200}>
            <LineChart data={s.evaluation} margin={{ left: -10, right: 8 }}>
              <CartesianGrid stroke={C.grid} vertical={false} />
              <XAxis dataKey="k" {...axisProps} />
              <YAxis {...axisProps} domain={["auto", "auto"]} />
              <ReferenceLine x={s.k} stroke="#0f2747" strokeDasharray="3 3" />
              <Tooltip content={<ChartTooltip labelFormatter={(k: number) => `k = ${k}`} />} />
              <Line isAnimationActive={false} dataKey="silhouette" name="Silhouette" stroke={C.baseline} strokeWidth={2} dot={{ r: 4 }} />
            </LineChart>
          </ResponsiveContainer>
          <table className="mt-3 w-full text-xs">
            <thead className="text-slate-500"><tr><th className="text-left">k</th><th className="text-right">Silhouette ↑</th><th className="text-right">Davies-Bouldin ↓</th><th className="text-right">Calinski-H. ↑</th><th className="text-right">Min size</th></tr></thead>
            <tbody>{s.evaluation.map((e) => (
              <tr key={e.k} className={e.k === s.k ? "font-semibold text-navy-900" : "text-slate-600"}>
                <td>{e.k}</td><td className="text-right">{fmt(e.silhouette, 3)}</td><td className="text-right">{fmt(e.davies_bouldin, 3)}</td>
                <td className="text-right">{fmt(e.calinski_harabasz, 0)}</td><td className="text-right">{e.min_cluster_size}</td>
              </tr>))}</tbody>
          </table>
          <p className="mt-3 text-xs text-slate-500">Rule: among k = 4…8 with ≥ 3 customers per cluster, the smallest k whose silhouette is within 0.005 of the best.</p>
        </Card>

        <Card className="xl:col-span-2" title="Segment distribution and characteristics" subtitle="Click a segment to filter the customer table and highlight it in the scatter plot">
          <div className="grid gap-3 md:grid-cols-2">
            {s.profiles.map((p) => (
              <button key={p.cluster_id} type="button" onClick={() => setSelected(selected === p.label ? null : p.label)}
                className={`rounded-lg border p-3 text-left transition ${selected === p.label ? "border-navy-700 ring-2 ring-navy-100" : "border-slate-200 hover:border-slate-300"}`}>
                <div className="flex items-center gap-2">
                  <span className="h-3 w-3 rounded-sm" style={{ background: colorOf(p.label) }} />
                  <span className="text-sm font-semibold text-navy-900">{p.label}</span>
                  <Badge>{p.size} customers</Badge>
                </div>
                <p className="mt-1 text-xs text-slate-500">{p.description}</p>
                <div className="mt-2 grid grid-cols-3 gap-2 text-xs">
                  <div><div className="text-slate-400">Avg</div><div className="font-medium">{fmt(p.avg_daily_kwh, 1)} kWh/d</div></div>
                  <div><div className="text-slate-400">Peak</div><div className="font-medium">{fmt(p.avg_peak_kw, 1)} kW</div></div>
                  <div><div className="text-slate-400">Flexibility</div><div className="font-medium">{pct(p.avg_flex_share, 0)}</div></div>
                </div>
                <div className="mt-2 flex flex-wrap gap-1">
                  {Object.entries(p.category_mix).map(([c, v]) => <Badge key={c} tone="slate">{titleCase(c)} {pct(v, 0)}</Badge>)}
                  {p.distinguishing_features.map((f) => (
                    <Badge key={f.feature} tone={f.direction === "high" ? "blue" : "orange"}>{f.direction === "high" ? "▲" : "▼"} {FEATURE_LABELS[f.feature] ?? f.feature}</Badge>
                  ))}
                </div>
              </button>
            ))}
          </div>
        </Card>
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        {([
          ["avg_daily_kwh", "Average consumption per segment", "kWh/day"],
          ["avg_peak_kw", "Average peak per segment", "kW"],
          ["flex_pct", "Estimated flexibility per segment", "% of peak-hour load"],
        ] as const).map(([key, title, unit]) => (
          <Card key={key} title={title} subtitle={unit}>
            <ResponsiveContainer width="100%" height={220}>
              <BarChart data={barData} layout="vertical" margin={{ left: 10, right: 16 }}>
                <CartesianGrid stroke={C.grid} horizontal={false} />
                <XAxis type="number" {...axisProps} />
                <YAxis type="category" dataKey="label" {...axisProps} width={130} tick={{ fontSize: 10, fill: "#6b7280" }} />
                <Tooltip content={<ChartTooltip unit={unit === "% of peak-hour load" ? "%" : unit} />} />
                <Bar isAnimationActive={false} dataKey={key} name={title} radius={[0, 4, 4, 0]}>
                  {barData.map((p) => <Cell key={p.label} fill={colorOf(p.label)} fillOpacity={!selected || selected === p.label ? 1 : 0.3} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </Card>
        ))}
      </div>

      <div className="mt-6 grid gap-6 xl:grid-cols-2">
        <Card title="Peak-hour share vs flexibility" subtitle={selected ? `Highlighted: ${selected} (others in grey)` : "Each dot is a customer. Select a segment above to highlight it."}>
          <ResponsiveContainer width="100%" height={300}>
            <ScatterChart margin={{ left: 0, right: 16 }}>
              <CartesianGrid stroke={C.grid} />
              <XAxis type="number" dataKey="peak_kwh_share" name="Peak-hour share" {...axisProps} tickFormatter={(v) => `${Math.round(v * 100)}%`} />
              <YAxis type="number" dataKey="flex_share" name="Flexibility share" {...axisProps} tickFormatter={(v) => `${Math.round(v * 100)}%`} />
              <ZAxis range={[60, 60]} />
              <Tooltip cursor={{ strokeDasharray: "3 3" }} content={({ active, payload }) => active && payload?.length ? (
                <div className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs shadow-md">
                  <div className="font-medium">{payload[0].payload.customer_id} · {payload[0].payload.segment}</div>
                  <div>Peak share {pct(payload[0].payload.peak_kwh_share, 0)} · Flex {pct(payload[0].payload.flex_share, 0)}</div>
                </div>) : null} />
              <Scatter isAnimationActive={false} data={s.assignments.filter((a) => selected && a.segment !== selected)} fill="#cbd5e1" />
              <Scatter isAnimationActive={false} data={s.assignments.filter((a) => !selected || a.segment === selected)} fill={selected ? colorOf(selected) : C.baseline} stroke="#fff" strokeWidth={1} />
            </ScatterChart>
          </ResponsiveContainer>
        </Card>
        <Card title="Cluster centroids (standardised)" subtitle="z-scores: blue = above portfolio mean, orange = below">
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead><tr><th className="pb-2 text-left text-slate-500">Feature</th>{s.profiles.map((p) => <th key={p.cluster_id} className="px-1 text-center font-medium text-slate-600" title={p.label}>{p.label.split(" ")[0]}…</th>)}</tr></thead>
              <tbody>
                {s.features_used.map((f) => (
                  <tr key={f}>
                    <td className="py-1 pr-2 text-slate-600" title={s.feature_descriptions[f]}>{FEATURE_LABELS[f] ?? f}</td>
                    {s.profiles.map((p) => (
                      <td key={p.cluster_id} className="px-1 py-1 text-center font-medium text-slate-800" style={{ background: zColor(p.centroid_z[f]) }}>{fmt(p.centroid_z[f], 1)}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {s.validation.available && (
            <Note>Validation on synthetic ground truth: adjusted Rand index vs hidden generator archetypes = {fmt(s.validation.adjusted_rand_index_vs_archetype, 2)}, vs customer category = {fmt(s.validation.adjusted_rand_index_vs_category, 2)}. Archetypes are never used as clustering input.</Note>
          )}
        </Card>
      </div>

      <Card className="mt-6" title={`Customer-level assignment (${rows.length})`} subtitle={selected ? `Filtered: ${selected}` : "All customers"}
        actions={selected && <Button variant="ghost" onClick={() => setSelected(null)}>Clear filter</Button>}>
        <div className="max-h-96 overflow-y-auto">
          <table className="w-full text-sm">
            <thead className="sticky top-0 bg-white text-left text-xs text-slate-500"><tr><th className="py-1">Customer</th><th>Segment</th><th>Category</th><th className="text-right">kWh/day</th><th className="text-right">Peak share</th><th className="text-right">Flex kW</th><th className="text-right">Distance to centroid</th></tr></thead>
            <tbody>{rows.map((a) => (
              <tr key={a.customer_id} className="border-t border-slate-100">
                <td className="py-1.5"><Link className="font-medium text-navy-700 hover:underline" to={`/recommendations?customer=${a.customer_id}`}>{a.customer_id}</Link></td>
                <td><span className="inline-flex items-center gap-1.5 text-xs"><span className="h-2 w-2 rounded-sm" style={{ background: colorOf(a.segment) }} />{a.segment}</span></td>
                <td className="text-xs">{titleCase(a.category)}</td>
                <td className="text-right">{fmt(a.daily_kwh, 1)}</td><td className="text-right">{pct(a.peak_kwh_share, 0)}</td>
                <td className="text-right">{fmt(a.flex_kw, 2)}</td><td className="text-right">{fmt(a.distance, 2)}</td>
              </tr>))}</tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
