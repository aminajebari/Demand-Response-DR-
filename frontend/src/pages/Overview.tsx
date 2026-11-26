import { Link } from "react-router-dom";
import { Area, AreaChart, CartesianGrid, Legend, ReferenceArea, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AlertTriangle, ArrowRight, Gauge, Layers, Users, Zap } from "lucide-react";
import { api } from "../services/api";
import { useApi } from "../hooks/useApi";
import { Badge, Card, ChartTooltip, ErrorState, Kpi, Loading, Note, PageHeader, axisProps } from "../components/ui";
import { CATEGORY_COLORS, C, fmt, hourLabel, pct, shortDate, titleCase } from "../lib/format";

const STEPS = [
  { k: "Analyze", to: "/analytics" }, { k: "Segment", to: "/segmentation" }, { k: "Target", to: "/campaigns" },
  { k: "Recommend", to: "/recommendations" }, { k: "Engage", to: "/portal" }, { k: "Measure", to: "/impact" },
  { k: "Improve", to: "/tariffs" },
];

export default function Overview() {
  const ov = useApi(() => api.overview());
  const prof = useApi(() => api.systemLoad("average_day"));
  if (ov.loading) return <Loading />;
  if (ov.error || !ov.data) return <ErrorState message={ov.error ?? "No data"} onRetry={ov.reload} />;
  const o = ov.data;
  const pw = o.peak_window;
  const cats = Object.keys(o.customers_by_category);

  return (
    <div>
      <PageHeader
        title="Portfolio overview"
        subtitle={<>Hourly smart-meter data of {o.n_customers} synthetic customers, {shortDate(o.period_start)} – {shortDate(o.period_end)} ({o.n_days} days).</>}
      />
      <nav aria-label="Workflow" className="mb-6 flex flex-wrap items-center gap-1.5">
        {STEPS.map((s, i) => (
          <span key={s.k} className="flex items-center gap-1.5">
            <Link to={s.to} className="rounded-full border border-slate-200 bg-white px-3 py-1 text-xs font-medium text-navy-800 hover:border-navy-700">{s.k}</Link>
            {i < STEPS.length - 1 && <ArrowRight className="h-3 w-3 text-slate-400" aria-hidden />}
          </span>
        ))}
      </nav>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Kpi label="Energy (period)" value={fmt(o.total_energy_mwh, 1)} unit="MWh" hint={`${fmt(o.avg_daily_energy_mwh, 2)} MWh / day`} icon={<Zap className="h-4 w-4" />} />
        <Kpi label="System peak" value={fmt(o.system_peak_kw, 0)} unit="kW" tone="warning"
          hint={`${shortDate(o.system_peak_timestamp)} at ${hourLabel(new Date(o.system_peak_timestamp).getHours())}`} icon={<AlertTriangle className="h-4 w-4 text-orange-600" />} />
        <Kpi label="Load factor" value={pct(o.load_factor, 1)} hint={`Average load ${fmt(o.average_load_kw, 0)} kW`} icon={<Gauge className="h-4 w-4" />} />
        <Kpi label="Behavioural flexibility" value={fmt(o.portfolio_flex_kw, 0)} unit="kW" tone="good"
          hint={`${fmt(o.portfolio_flex_pct_of_peak, 1)} % of system peak (estimate)`} icon={<Layers className="h-4 w-4 text-emerald-600" />} />
      </div>

      <div className="mt-6 grid gap-6 xl:grid-cols-3">
        <Card className="xl:col-span-2" title="Average weekday load by customer category"
          subtitle={`Stacked kW. Shaded: detected peak window ${hourLabel(pw.window_start_hour)}–${hourLabel(pw.window_end_hour)} (highest 4-hour average system load).`}>
          {prof.data ? (
            <ResponsiveContainer width="100%" height={300}>
              <AreaChart data={prof.data.points} margin={{ left: 0, right: 8, top: 8 }}>
                <CartesianGrid stroke={C.grid} vertical={false} />
                <XAxis dataKey="hour" {...axisProps} tickFormatter={(h) => `${h}h`} />
                <YAxis {...axisProps} unit=" kW" width={70} />
                <ReferenceArea x1={pw.window_start_hour} x2={pw.window_end_hour - 1} fill={C.serious} fillOpacity={0.12} />
                <Tooltip content={<ChartTooltip unit="kW" labelFormatter={(h: number) => hourLabel(h)} />} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                {cats.map((c) => (
                  <Area isAnimationActive={false} key={c} type="monotone" dataKey={`weekday_${c}`} name={titleCase(c)} stackId="1"
                    stroke="#ffffff" strokeWidth={2} fill={CATEGORY_COLORS[c]} fillOpacity={0.85} />
                ))}
              </AreaChart>
            </ResponsiveContainer>
          ) : <Loading />}
        </Card>

        <Card title="Peak-demand diagnosis" subtitle="Derived from the data, not predefined">
          <dl className="space-y-3 text-sm">
            <div className="flex justify-between"><dt className="text-slate-500">Peak window</dt><dd className="font-medium">{hourLabel(pw.window_start_hour)}–{hourLabel(pw.window_end_hour)}</dd></div>
            <div className="flex justify-between"><dt className="text-slate-500">Peak hour of day</dt><dd className="font-medium">{hourLabel(pw.peak_hour_of_day)}</dd></div>
            <div className="flex justify-between"><dt className="text-slate-500">Hours above P95 ({fmt(pw.p95_threshold_kw, 0)} kW)</dt><dd className="font-medium">{pw.hours_above_p95}</dd></div>
          </dl>
          <h3 className="mt-5 mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Highest-peak days</h3>
          <ul className="space-y-1.5 text-sm">
            {pw.top_peak_days.map((d) => (
              <li key={d.date} className="flex items-center justify-between">
                <span className="flex items-center gap-2"><AlertTriangle className="h-3.5 w-3.5 text-orange-500" aria-hidden />{shortDate(d.date)}</span>
                <span className="font-medium">{fmt(d.peak_kw, 0)} kW</span>
              </li>
            ))}
          </ul>
          <Note>These days are natural candidates for DR events (e.g. CPP or PTR) in the Campaign module.</Note>
        </Card>
      </div>

      <div className="mt-6 grid gap-6 xl:grid-cols-3">
        <Card className="xl:col-span-2" title="Largest consumers" subtitle="Top 10 by average daily energy"
          actions={<Link to="/analytics" className="text-xs font-medium text-navy-700 hover:underline">All customers →</Link>}>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-left text-xs text-slate-500">
                <tr><th className="pb-2">Customer</th><th>Category</th><th>Segment</th><th className="text-right">kWh/day</th><th className="text-right">Peak kW</th><th className="text-right">Peak-hour share</th><th className="text-right">Flex kW</th></tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {o.top_consumers.map((c) => (
                  <tr key={c.customer_id} className="hover:bg-slate-50">
                    <td className="py-2 font-medium"><Link className="text-navy-700 hover:underline" to={`/recommendations?customer=${c.customer_id}`}>{c.customer_id}</Link></td>
                    <td><span className="inline-flex items-center gap-1.5"><span className="h-2 w-2 rounded-full" style={{ background: CATEGORY_COLORS[c.category] }} />{titleCase(c.category)}</span></td>
                    <td className="text-xs text-slate-600">{c.segment ?? "–"}</td>
                    <td className="text-right">{fmt(c.daily_kwh, 0)}</td>
                    <td className="text-right">{fmt(c.max_kw, 1)}</td>
                    <td className="text-right">{pct(c.peak_kwh_share, 0)}</td>
                    <td className="text-right">{fmt(c.flex_kw, 1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
        <Card title="Portfolio composition">
          <ul className="space-y-3 text-sm">
            {cats.map((c) => (
              <li key={c}>
                <div className="flex justify-between">
                  <span className="flex items-center gap-2"><Users className="h-3.5 w-3.5 text-slate-400" />{titleCase(c)}</span>
                  <span className="text-slate-600">{o.customers_by_category[c]} customers · {fmt(o.energy_by_category_mwh[c], 1)} MWh</span>
                </div>
                <div className="mt-1 h-2 rounded-full bg-slate-100">
                  <div className="h-2 rounded-full" style={{ width: `${(100 * o.energy_by_category_mwh[c]) / o.total_energy_mwh}%`, background: CATEGORY_COLORS[c] }} />
                </div>
              </li>
            ))}
          </ul>
          {o.segmentation && (
            <div className="mt-5 text-sm">
              <Badge tone="blue">{o.segmentation.k} segments</Badge>{" "}
              <span className="text-slate-500">silhouette {fmt(o.segmentation.silhouette, 3)}</span>
            </div>
          )}
          <Note>IEA (2016, p.154) reports demand-response potential of "around 15% of peak demand". The behavioural estimate here is a model assumption, not a measurement.</Note>
        </Card>
      </div>
    </div>
  );
}
