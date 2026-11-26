import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ReferenceArea, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { FlaskConical } from "lucide-react";
import { api } from "../services/api";
import { useApi } from "../hooks/useApi";
import { Card, ChartTooltip, ErrorState, Field, Kpi, Loading, Note, PageHeader, Segmented, axisProps, inputCls } from "../components/ui";
import { C, eur, fmt, hourLabel, pct, shortDate } from "../lib/format";

export default function Impact() {
  const [params, setParams] = useSearchParams();
  const cid = params.get("campaign") ? Number(params.get("campaign")) : undefined;
  const imp = useApi(() => api.impact(cid), [cid]);
  const [dayIdx, setDayIdx] = useState(0);
  const [variant, setVariant] = useState<"unadjusted" | "adjusted">("adjusted");

  if (imp.loading) return <Loading />;
  if (imp.error || !imp.data) return <ErrorState message={imp.error ?? ""} onRetry={imp.reload} />;
  if (!imp.data.available) {
    return (
      <div>
        <PageHeader title="Impact evaluation" />
        <Note>{imp.data.message} <Link className="font-medium underline" to="/campaigns">Go to Campaign management →</Link></Note>
      </div>
    );
  }
  const r = imp.data.results!;
  const camp = imp.data.campaign!;
  const di = Math.min(dayIdx, r.portfolio_profiles.length - 1);
  const [ws, we] = [camp.window_start_hour, camp.window_end_hour];
  const port = r.portfolio_profiles[di].baseline.map((b, h) => ({ hour: h, baseline: b, after: r.portfolio_profiles[di].after[h] }));
  const pp = r.measurement.participant_profiles[di];
  const mv = pp.counterfactual.map((c, h) => ({
    hour: h, counterfactual: c, after: pp.after[h], estimate: variant === "adjusted" ? pp.adjusted_baseline[h] : pp.estimated_baseline[h],
  }));
  const acc = variant === "adjusted" ? r.measurement.adjusted_baseline_accuracy_per_event : r.measurement.baseline_accuracy_per_event;
  const measured = variant === "adjusted" ? r.measurement.participants_window_reduction_measured_adjusted_kwh : r.measurement.participants_window_reduction_measured_kwh;

  return (
    <div>
      <PageHeader title="Impact evaluation"
        subtitle={<>Campaign <strong>{camp.name}</strong> · {camp.mechanism.toUpperCase()} · window {r.window} · event days {r.event_days.map(shortDate).join(", ")}</>}
        actions={<Field label="Campaign"><select aria-label="Campaign" className={inputCls + " w-72!"} value={camp.id} onChange={(e) => { setParams({ campaign: e.target.value }); setDayIdx(0); }}>
          {imp.data.campaigns.map((c) => <option key={c.id} value={c.id}>#{c.id} {c.name}</option>)}</select></Field>} />
      <Note tone="warning"><FlaskConical className="mr-1 inline h-3.5 w-3.5" />Simulated results on synthetic data. "Baseline" below is the exact counterfactual (the unmodified synthetic load), available only because this is a simulation. They are not real-world savings.</Note>

      <div className="mt-4 grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Kpi label="Baseline consumption" value={fmt(r.total_baseline_kwh / 1000, 2)} unit="MWh" hint="Portfolio, event days" />
        <Kpi label="Consumption after DR" value={fmt(r.total_after_kwh / 1000, 2)} unit="MWh" hint="Portfolio, event days" />
        <Kpi label="Peak before → after" value={`${fmt(r.peak_before_kw, 0)} → ${fmt(r.peak_after_kw, 0)}`} unit="kW" hint={`−${fmt(r.peak_reduction_kw, 1)} kW`} />
        <Kpi label="Peak-load reduction" value={fmt(r.peak_reduction_pct, 2)} unit="%" tone="good" />
        <Kpi label="Energy genuinely avoided" value={fmt(r.energy_avoided_kwh, 1)} unit="kWh" tone="good" hint="Not consumed at all" />
        <Kpi label="Energy shifted" value={fmt(r.energy_shifted_kwh, 1)} unit="kWh" hint="Consumed outside the window — not a saving" />
        <Kpi label="Customer savings" value={eur(r.customer_savings_total)} hint={r.ptr_rebates_paid ? `incl. ${eur(r.ptr_rebates_paid)} PTR rebates` : "on event days"} />
        <Kpi label="Participation rate" value={pct(r.participation_rate, 0)} hint={`${r.participants} of ${r.targeted} targeted`} />
      </div>

      <div className="mt-6 grid gap-6 xl:grid-cols-3">
        <Card className="xl:col-span-2" title="Portfolio load: baseline vs after DR"
          actions={<Segmented label="Event day" value={String(di)} onChange={(v) => setDayIdx(Number(v))}
            options={r.portfolio_profiles.map((p, i) => ({ value: String(i), label: shortDate(p.date) }))} />}>
          <ResponsiveContainer width="100%" height={300}>
            <LineChart data={port} margin={{ left: 0, right: 8 }}>
              <CartesianGrid stroke={C.grid} vertical={false} />
              <ReferenceArea x1={ws} x2={we - 1} fill={C.serious} fillOpacity={0.12} />
              <XAxis dataKey="hour" {...axisProps} tickFormatter={(h) => `${h}h`} />
              <YAxis {...axisProps} unit=" kW" width={70} domain={["auto", "auto"]} />
              <Tooltip content={<ChartTooltip unit="kW" labelFormatter={(h: number) => hourLabel(h)} />} />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Line isAnimationActive={false} dataKey="baseline" name="Baseline (no DR)" stroke={C.baseline} strokeWidth={2} dot={false} />
              <Line isAnimationActive={false} dataKey="after" name="After DR (simulated)" stroke={C.after} strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
          <p className="text-xs text-slate-500">Shaded: event window. Load removed from the window reappears at night (shifted) unless it was avoided.</p>
        </Card>
        <Card title="Energy accounting" subtitle="Shifting and reduction are never mixed">
          <dl className="space-y-3 text-sm">
            <div className="flex justify-between"><dt className="text-slate-500">Reduction inside the window</dt><dd className="font-semibold">{fmt(r.window_energy_reduction_kwh, 1)} kWh</dd></div>
            <div className="flex justify-between pl-4"><dt className="text-slate-500">of which shifted to other hours</dt><dd>{fmt(r.energy_shifted_kwh, 1)} kWh</dd></div>
            <div className="flex justify-between pl-4"><dt className="text-slate-500">of which genuinely avoided</dt><dd>{fmt(r.energy_avoided_kwh, 1)} kWh</dd></div>
          </dl>
          <div className="mt-4 flex h-3 overflow-hidden rounded-full">
            <div style={{ width: `${(100 * r.energy_shifted_kwh) / Math.max(1, r.window_energy_reduction_kwh)}%`, background: C.baseline }} />
            <div className="ml-[2px] flex-1" style={{ background: C.after }} />
          </div>
          <div className="mt-1 flex justify-between text-[11px] text-slate-500"><span>Shifted</span><span>Avoided</span></div>
          <h3 className="mt-5 mb-1 text-xs font-semibold uppercase text-slate-500">Formulas</h3>
          <ul className="space-y-1 text-[11px] text-slate-600">{Object.entries(r.formulas).map(([k, v]) => <li key={k}><strong>{k}</strong>: {v}</li>)}</ul>
        </Card>
      </div>

      <div className="mt-6 grid gap-6 xl:grid-cols-2">
        <Card title="Segment-level performance" subtitle="Energy reduced in the window (kWh), split into shifted and avoided">
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={r.segments} layout="vertical" margin={{ left: 10, right: 16 }}>
              <CartesianGrid stroke={C.grid} horizontal={false} />
              <XAxis type="number" {...axisProps} unit=" kWh" />
              <YAxis type="category" dataKey="segment" {...axisProps} width={150} tick={{ fontSize: 10, fill: "#6b7280" }} />
              <Tooltip content={<ChartTooltip unit="kWh" />} />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Bar isAnimationActive={false} dataKey="energy_shifted_kwh" name="Shifted" stackId="a" fill={C.baseline} stroke="#fff" strokeWidth={2} />
              <Bar isAnimationActive={false} dataKey="energy_avoided_kwh" name="Avoided" stackId="a" fill={C.after} stroke="#fff" strokeWidth={2} radius={[0, 4, 4, 0]} />
            </BarChart>
          </ResponsiveContainer>
          <table className="mt-2 w-full text-xs">
            <thead className="text-left text-slate-500"><tr><th>Segment</th><th className="text-right">Targeted</th><th className="text-right">Participation</th><th className="text-right">kW / participant</th><th className="text-right">Savings</th></tr></thead>
            <tbody>{r.segments.map((s) => (
              <tr key={s.segment} className="border-t border-slate-100"><td className="py-1">{s.segment}</td><td className="text-right">{s.targeted}</td>
                <td className="text-right">{pct(s.participation_rate, 0)}</td><td className="text-right">{fmt(s.avg_reduction_kw_per_participant, 2)}</td><td className="text-right">{eur(s.customer_savings)}</td></tr>))}</tbody>
          </table>
        </Card>
        <Card title="Measurement & verification (M&V)" subtitle="How a utility would measure the same event without knowing the counterfactual"
          actions={<Segmented label="Baseline variant" value={variant} onChange={setVariant} options={[{ value: "unadjusted", label: "Comparable days" }, { value: "adjusted", label: "+ same-day adj." }]} />}>
          <ResponsiveContainer width="100%" height={240}>
            <LineChart data={mv} margin={{ left: 0, right: 8 }}>
              <CartesianGrid stroke={C.grid} vertical={false} />
              <ReferenceArea x1={ws} x2={we - 1} fill={C.serious} fillOpacity={0.12} />
              <XAxis dataKey="hour" {...axisProps} tickFormatter={(h) => `${h}h`} />
              <YAxis {...axisProps} unit=" kW" width={64} domain={["auto", "auto"]} />
              <Tooltip content={<ChartTooltip unit="kW" labelFormatter={(h: number) => hourLabel(h)} />} />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Line isAnimationActive={false} dataKey="counterfactual" name="True counterfactual" stroke={C.baseline} strokeWidth={2} dot={false} />
              <Line isAnimationActive={false} dataKey="estimate" name="Estimated baseline" stroke={C.estimate} strokeWidth={2} strokeDasharray="6 4" dot={false} />
              <Line isAnimationActive={false} dataKey="after" name="Metered after DR" stroke={C.after} strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
          <div className="mt-3 grid grid-cols-2 gap-3 text-sm">
            <div className="rounded-lg bg-slate-50 p-3"><div className="text-xs text-slate-500">True reduction (participants)</div><div className="font-semibold">{fmt(r.measurement.participants_window_reduction_true_kwh, 1)} kWh</div></div>
            <div className="rounded-lg bg-slate-50 p-3"><div className="text-xs text-slate-500">Measured with this baseline</div><div className="font-semibold">{fmt(measured, 1)} kWh</div></div>
          </div>
          <table className="mt-3 w-full text-xs"><thead className="text-left text-slate-500"><tr><th>Event</th><th className="text-right">Baseline bias</th><th className="text-right">MAE</th></tr></thead>
            <tbody>{acc.map((a) => <tr key={a.date} className="border-t border-slate-100"><td className="py-1">{shortDate(a.date)}</td><td className="text-right">{fmt(a.bias_kwh, 1)} kWh ({fmt(a.bias_pct, 1)} %)</td><td className="text-right">{fmt(a.mae_kwh, 1)} kWh/h</td></tr>)}</tbody></table>
          <Note>{r.measurement.method}. Event days are the hottest, highest-peak days, so comparable-day baselines tend to underestimate them; a capped same-day adjustment on morning hours ({r.measurement.adjustment_hours?.map((h) => `${h}h`).join(", ")}) reduces the bias — the accuracy vs simplicity trade-off described by IEA (2016, p.165).</Note>
        </Card>
      </div>

      <Card className="mt-6" title="Simulation assumptions">
        <ul className="list-disc space-y-1 pl-5 text-sm text-slate-600">{r.assumptions.map((a) => <li key={a}>{a}</li>)}</ul>
      </Card>
    </div>
  );
}
