import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, ReferenceArea, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { Search } from "lucide-react";
import { api, type LoadGranularity } from "../services/api";
import { useApi } from "../hooks/useApi";
import { Heatmap } from "../components/Heatmap";
import { Badge, Card, ChartTooltip, ErrorState, Kpi, Loading, PageHeader, Segmented, axisProps, inputCls } from "../components/ui";
import { CATEGORY_COLORS, C, fmt, hourLabel, pct, shortDate, titleCase } from "../lib/format";
import type { CustomerRow } from "../types";

function SystemLoadChart({ g }: { g: LoadGranularity }) {
  const { data, loading, error, reload } = useApi(() => api.systemLoad(g), [g]);
  if (loading) return <Loading />;
  if (error || !data) return <ErrorState message={error ?? ""} onRetry={reload} />;
  if (g === "daily") {
    return (
      <ResponsiveContainer width="100%" height={300}>
        <BarChart data={data.points} margin={{ left: 0, right: 8 }} barCategoryGap={2}>
          <CartesianGrid stroke={C.grid} vertical={false} />
          <XAxis dataKey="date" {...axisProps} tickFormatter={(d) => d.slice(8)} />
          <YAxis {...axisProps} unit=" kWh" width={80} />
          <Tooltip content={<ChartTooltip unit="kWh" labelFormatter={(d: string) => shortDate(d)} />} />
          <Bar isAnimationActive={false} dataKey="total" name="Daily energy" radius={[4, 4, 0, 0]}>
            {data.points.map((p) => <Cell key={p.date} fill={["Sat", "Sun"].includes(p.weekday) ? C.muted : C.baseline} />)}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    );
  }
  const x = g === "hourly" ? "timestamp" : "label";
  return (
    <ResponsiveContainer width="100%" height={300}>
      <LineChart data={data.points} margin={{ left: 0, right: 8 }}>
        <CartesianGrid stroke={C.grid} vertical={false} />
        <XAxis dataKey={x} {...axisProps} minTickGap={40}
          tickFormatter={(v: string) => (g === "hourly" ? v.slice(5, 10) : v.split(" ")[0])} />
        <YAxis {...axisProps} unit=" kW" width={70} />
        <Tooltip content={<ChartTooltip unit="kW" labelFormatter={(v: string) => (g === "hourly" ? v.replace("T", " ").slice(0, 16) : v)} />} />
        <Legend wrapperStyle={{ fontSize: 12 }} />
        {["residential", "commercial", "industrial"].map((c) => (
          <Line isAnimationActive={false} key={c} type="monotone" dataKey={c} name={titleCase(c)} stroke={CATEGORY_COLORS[c]} dot={false} strokeWidth={1.5} />
        ))}
        <Line isAnimationActive={false} type="monotone" dataKey="total" name="Total" stroke="#0f2747" dot={false} strokeWidth={2} />
      </LineChart>
    </ResponsiveContainer>
  );
}

function CustomerExplorer() {
  const [params, setParams] = useSearchParams();
  const [category, setCategory] = useState("");
  const [search, setSearch] = useState("");
  const list = useApi(() => api.customers({ category, search, sort: "daily_kwh", limit: 1000 }), [category, search]);
  const selected = params.get("customer") ?? list.data?.items[0]?.id ?? null;
  const detail = useApi(() => (selected ? api.customer(selected) : Promise.resolve(null)), [selected]);
  const hourly = useApi(() => (selected ? api.consumption(selected, "hourly") : Promise.resolve(null)), [selected]);
  const avg = useApi(() => (selected ? api.consumption(selected, "average_day") : Promise.resolve(null)), [selected]);
  const heat = useApi(() => (selected ? api.heatmap(selected) : Promise.resolve(null)), [selected]);

  return (
    <div className="grid gap-6 xl:grid-cols-[340px_1fr]">
      <Card title="Customers" subtitle="Pseudonymous IDs only (data minimisation)">
        <div className="mb-3 flex gap-2">
          <div className="relative flex-1">
            <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" aria-hidden />
            <input aria-label="Search customer" className={`${inputCls} pl-8`} placeholder="Search ID" value={search} onChange={(e) => setSearch(e.target.value)} maxLength={16} />
          </div>
          <select aria-label="Filter by category" className={inputCls + " w-36!"} value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="">All</option><option value="residential">Residential</option>
            <option value="commercial">Commercial</option><option value="industrial">Industrial</option>
          </select>
        </div>
        {list.loading ? <Loading /> : list.error ? <ErrorState message={list.error} /> : (
          <div className="max-h-[560px] overflow-y-auto">
            <table className="w-full text-sm">
              <thead className="sticky top-0 bg-white text-left text-xs text-slate-500"><tr><th className="py-1">ID</th><th>Category</th><th className="text-right">kWh/day</th><th className="text-right">Peak share</th></tr></thead>
              <tbody>
                {list.data!.items.map((c: CustomerRow) => (
                  <tr key={c.id} onClick={() => setParams({ customer: c.id })}
                    className={`cursor-pointer border-t border-slate-100 ${c.id === selected ? "bg-navy-100" : "hover:bg-slate-50"}`}>
                    <td className="py-1.5 font-medium">{c.id}</td>
                    <td><span className="inline-flex items-center gap-1.5 text-xs"><span className="h-2 w-2 rounded-full" style={{ background: CATEGORY_COLORS[c.category] }} />{titleCase(c.category)}</span></td>
                    <td className="text-right">{fmt(c.daily_kwh, 1)}</td>
                    <td className="text-right">{pct(c.peak_kwh_share, 0)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="mt-2 text-xs text-slate-400">{list.data!.total} customers</p>
          </div>
        )}
      </Card>

      <div className="space-y-6">
        {detail.data && (
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <Kpi label={`${detail.data.customer.id} · ${titleCase(detail.data.customer.category)}`} value={fmt(detail.data.features.daily_kwh, 1)} unit="kWh/day"
              hint={detail.data.segment?.label ?? "not segmented"} />
            <Kpi label="Peak hourly load" value={fmt(detail.data.features.max_kw, 2)} unit="kW" hint={`Contracted ${detail.data.customer.contracted_power_kw} kW`} />
            <Kpi label="Peak-hour share (17–22h)" value={pct(detail.data.features.peak_kwh_share, 0)} tone="warning" hint={`Off-peak share ${pct(detail.data.features.offpeak_kwh_share, 0)}`} />
            <Kpi label="Variability (CV)" value={fmt(detail.data.features.cv, 2)} hint={`Base load ${fmt(detail.data.features.baseload_kw, 2)} kW`} />
          </div>
        )}
        <Card title="Hourly consumption history" subtitle={`${selected} · every hourly meter reading of the period`}>
          {hourly.data ? (
            <ResponsiveContainer width="100%" height={240}>
              <LineChart data={hourly.data.points} margin={{ left: 0, right: 8 }}>
                <CartesianGrid stroke={C.grid} vertical={false} />
                <XAxis dataKey="timestamp" {...axisProps} minTickGap={50} tickFormatter={(v: string) => v.slice(5, 10)} />
                <YAxis {...axisProps} unit=" kW" width={64} />
                <Tooltip content={<ChartTooltip unit="kW" labelFormatter={(v: string) => v.replace("T", " ").slice(0, 16)} />} />
                <Line isAnimationActive={false} type="monotone" dataKey="kw" name="Consumption" stroke={C.baseline} dot={false} strokeWidth={1.5} />
              </LineChart>
            </ResponsiveContainer>
          ) : <Loading />}
        </Card>
        <div className="grid gap-6 lg:grid-cols-2">
          <Card title="Typical day" subtitle="Average by hour: weekday, weekend, and segment average">
            {avg.data ? (
              <ResponsiveContainer width="100%" height={240}>
                <LineChart data={avg.data.points} margin={{ left: 0, right: 8 }}>
                  <CartesianGrid stroke={C.grid} vertical={false} />
                  <ReferenceArea x1={17} x2={21} fill={C.serious} fillOpacity={0.12} />
                  <XAxis dataKey="hour" {...axisProps} tickFormatter={(h) => `${h}h`} />
                  <YAxis {...axisProps} unit=" kW" width={64} />
                  <Tooltip content={<ChartTooltip unit="kW" labelFormatter={(h: number) => hourLabel(h)} />} />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Line isAnimationActive={false} dataKey="weekday_kw" name="Weekday" stroke={C.baseline} dot={false} strokeWidth={2} />
                  <Line isAnimationActive={false} dataKey="weekend_kw" name="Weekend" stroke="#f47230" dot={false} strokeWidth={2} />
                  <Line isAnimationActive={false} dataKey="segment_avg_kw" name="Segment average" stroke={C.muted} strokeDasharray="4 3" dot={false} strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            ) : <Loading />}
          </Card>
          <Card title="Day × hour heatmap" subtitle="Peak hours 17–22 highlighted on the axis">
            {heat.data ? <Heatmap {...heat.data} highlightHours={[17, 22]} /> : <Loading />}
          </Card>
        </div>
        {detail.data && (
          <Card title="Self-declared appliances" subtitle="From the (simulated) enrolment questionnaire — no device or sensor installed">
            <div className="flex flex-wrap gap-2">
              {Object.entries(detail.data.customer).filter(([k]) => k.startsWith("has_")).map(([k, v]) => (
                <Badge key={k} tone={v ? "green" : "slate"}>{v ? "✓" : "–"} {titleCase(k.replace("has_", ""))}</Badge>
              ))}
              <Badge tone={detail.data.customer.consent_dr_programs ? "blue" : "red"}>
                {detail.data.customer.consent_dr_programs ? "Opted in to DR programmes" : "Not opted in"}
              </Badge>
            </div>
          </Card>
        )}
      </div>
    </div>
  );
}

export default function Analytics() {
  const [g, setG] = useState<LoadGranularity>("hourly");
  const heat = useApi(() => api.heatmap());
  const quality = useApi(() => api.quality());
  const q = quality.data?.report as Record<string, number> | undefined;
  const subtitle = useMemo(() => ({
    hourly: "System load (kW) for every hour of the period, by customer category",
    daily: "Daily energy (kWh); weekends in grey",
    weekly_profile: "Average weekly profile: mean kW for each weekday and hour",
    average_day: "",
  })[g], [g]);

  return (
    <div>
      <PageHeader title="Consumption analytics" subtitle="Smart-meter history: hourly, daily and weekly views of the portfolio and of each customer." />
      <div className="grid gap-6 xl:grid-cols-3">
        <Card className="xl:col-span-2" title="System load" subtitle={subtitle}
          actions={<Segmented label="Granularity" value={g} onChange={setG}
            options={[{ value: "hourly", label: "Hourly" }, { value: "daily", label: "Daily" }, { value: "weekly_profile", label: "Weekly" }]} />}>
          <SystemLoadChart g={g} />
        </Card>
        <Card title="Data quality" subtitle="Validation & cleaning of the raw meter file">
          {q ? (
            <dl className="grid grid-cols-2 gap-y-2 text-sm">
              <dt className="text-slate-500">Input rows</dt><dd className="text-right font-medium">{fmt(q.input_rows, 0)}</dd>
              <dt className="text-slate-500">Missing values</dt><dd className="text-right font-medium">{q.missing_values}</dd>
              <dt className="text-slate-500">Negative readings</dt><dd className="text-right font-medium">{q.negative_values}</dd>
              <dt className="text-slate-500">Spikes removed</dt><dd className="text-right font-medium">{q.outliers_removed}</dd>
              <dt className="text-slate-500">Duplicates</dt><dd className="text-right font-medium">{q.duplicate_rows}</dd>
              <dt className="text-slate-500">Imputed cells</dt><dd className="text-right font-medium">{q.imputed_cells} ({fmt(q.imputed_share_pct, 2)} %)</dd>
            </dl>
          ) : <Loading />}
          {quality.data && (
            <div className="mt-4 flex flex-wrap gap-1.5">
              {Object.entries(quality.data.integrity).map(([k, v]) => <Badge key={k} tone={v ? "green" : "red"}>{v ? "✓" : "✗"} {titleCase(k)}</Badge>)}
            </div>
          )}
        </Card>
      </div>
      <Card className="mt-6" title="System load heatmap" subtitle="Each cell = total portfolio load for one hour of one day (kW)">
        {heat.data ? <Heatmap {...heat.data} highlightHours={[17, 22]} /> : <Loading />}
      </Card>
      <h2 className="mt-8 mb-3 text-lg font-semibold text-navy-900">Customer explorer</h2>
      <CustomerExplorer />
    </div>
  );
}
