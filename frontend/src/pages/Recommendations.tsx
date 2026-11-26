import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { CartesianGrid, Legend, Line, LineChart, ReferenceArea, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ArrowRightLeft, Clock, Leaf, MinusCircle, ShieldCheck, Zap } from "lucide-react";
import { api } from "../services/api";
import { useApi } from "../hooks/useApi";
import { Badge, Card, ChartTooltip, ErrorState, Field, Kpi, Loading, Note, PageHeader, Segmented, axisProps, inputCls } from "../components/ui";
import { C, eur, fmt, hourLabel, titleCase } from "../lib/format";
import type { Recommendation } from "../types";

const TYPE_META = {
  load_shifting: { label: "Load shifting", tone: "blue" as const, icon: ArrowRightLeft },
  energy_reduction: { label: "Energy reduction", tone: "green" as const, icon: MinusCircle },
  peak_staggering: { label: "Peak staggering", tone: "violet" as const, icon: Zap },
};

export function RecommendationCard({ r }: { r: Recommendation }) {
  const meta = TYPE_META[r.type];
  const Icon = meta.icon;
  return (
    <article className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="flex flex-wrap items-center gap-2">
        <Icon className="h-4 w-4 text-navy-700" aria-hidden />
        <h3 className="text-sm font-semibold text-navy-900">{r.title}</h3>
        <Badge tone={meta.tone}>{meta.label}</Badge>
        <Badge tone={r.confidence === "high" ? "green" : r.confidence === "medium" ? "blue" : "slate"}>
          <ShieldCheck className="h-3 w-3" aria-hidden /> {titleCase(r.confidence)} confidence
        </Badge>
      </div>
      <dl className="mt-3 grid gap-2 text-sm md:grid-cols-2">
        <div><dt className="text-xs font-medium text-orange-700">Detected problem</dt><dd className="text-slate-700">{r.problem}</dd></div>
        <div><dt className="text-xs font-medium text-emerald-700">Recommended behaviour</dt><dd className="text-slate-700">{r.action}</dd></div>
      </dl>
      <div className="mt-3 grid grid-cols-2 gap-2 rounded-lg bg-slate-50 p-3 text-xs md:grid-cols-5">
        <div><div className="text-slate-400"><Clock className="mr-1 inline h-3 w-3" />Window</div><div className="font-medium">{r.from_window}{r.to_window ? ` → ${r.to_window}` : ""}</div></div>
        <div><div className="text-slate-400">Shifted / month</div><div className="font-medium">{fmt(r.energy_shifted_kwh_month, 1)} kWh</div></div>
        <div><div className="text-slate-400">Avoided / month</div><div className="font-medium">{fmt(r.energy_avoided_kwh_month, 1)} kWh</div></div>
        <div><div className="text-slate-400">Peak reduction</div><div className="font-medium">{fmt(r.peak_reduction_kw, 2)} kW</div></div>
        <div><div className="text-slate-400">Savings / month</div><div className="font-medium">{eur(r.savings_month)}</div></div>
      </div>
      <p className="mt-3 rounded-lg border-l-4 border-emerald-500 bg-emerald-50/60 px-3 py-2 text-sm text-slate-700">{r.explanation}</p>
      <details className="mt-2 text-xs text-slate-500">
        <summary className="cursor-pointer select-none">Evidence & assumptions</summary>
        <ul className="mt-1 list-disc pl-5">
          {r.evidence.map((e) => <li key={e}>Evidence: {e}</li>)}
          {r.assumptions.map((a) => <li key={a}>Assumption: {a}</li>)}
          <li>CO₂: {r.co2_avoided_kg_month == null ? "not estimated (no documented emission factor configured)" : `${fmt(r.co2_avoided_kg_month, 1)} kg avoided / month`}</li>
        </ul>
      </details>
    </article>
  );
}

function BaselinePanel({ customer, dates }: { customer: string; dates: string[] }) {
  const [day, setDay] = useState(dates[dates.length - 3] ?? dates[0]);
  const [method, setMethod] = useState<"average" | "high_x_of_y">("average");
  const [adjust, setAdjust] = useState(false);
  const b = useApi(() => api.baseline(customer, day, method, adjust), [customer, day, method, adjust]);
  const data = b.data ? b.data.hours.map((h) => ({ hour: h, baseline: b.data!.baseline[h], actual: b.data!.actual[h] })) : [];
  return (
    <Card title="Baseline model" subtitle="What would the customer have consumed without DR? (IEA 2016, Fig. 6.6: baseline on past consumption)">
      <div className="mb-3 grid gap-3 sm:grid-cols-3">
        <Field label="Day"><select aria-label="Baseline day" className={inputCls} value={day} onChange={(e) => setDay(e.target.value)}>{dates.map((d) => <option key={d}>{d}</option>)}</select></Field>
        <Field label="Method"><select aria-label="Baseline method" className={inputCls} value={method} onChange={(e) => setMethod(e.target.value as typeof method)}>
          <option value="average">Average of 10 comparable days</option><option value="high_x_of_y">High 5 of 10</option></select></Field>
        <Field label="Same-day adjustment"><label className="flex items-center gap-2 pt-2 text-sm"><input type="checkbox" checked={adjust} onChange={(e) => setAdjust(e.target.checked)} /> Adjust on 13–16 h (±20 % cap)</label></Field>
      </div>
      {b.loading ? <Loading /> : b.error ? <ErrorState message={b.error} /> : (
        <>
          <ResponsiveContainer width="100%" height={240}>
            <LineChart data={data} margin={{ left: 0, right: 8 }}>
              <CartesianGrid stroke={C.grid} vertical={false} />
              <ReferenceArea x1={17} x2={21} fill={C.serious} fillOpacity={0.12} />
              <XAxis dataKey="hour" {...axisProps} tickFormatter={(h) => `${h}h`} />
              <YAxis {...axisProps} unit=" kW" width={64} />
              <Tooltip content={<ChartTooltip unit="kW" labelFormatter={(h: number) => hourLabel(h)} />} />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Line isAnimationActive={false} dataKey="actual" name="Metered (no DR event)" stroke={C.baseline} strokeWidth={2} dot={false} />
              <Line isAnimationActive={false} dataKey="baseline" name="Estimated baseline" stroke={C.estimate} strokeDasharray="6 4" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
          <p className="mt-2 text-xs text-slate-500">
            Days used: {b.data!.days_used.join(", ")}. Adjustment factor {fmt(b.data!.adjustment_factor, 3)}.
            Error in 17–22 h: bias {fmt(b.data!.accuracy_in_peak_window.bias_kwh, 2)} kWh ({fmt(b.data!.accuracy_in_peak_window.bias_pct, 1)} %), MAE {fmt(b.data!.accuracy_in_peak_window.mae_kwh, 2)} kWh/h.
          </p>
          <Note>No DR event happened on this day in the synthetic data, so the gap between the two curves is the baseline's own error — the source of over/under-estimation and gaming risks discussed by IEA (2016, p.165).</Note>
        </>
      )}
    </Card>
  );
}

export default function Recommendations() {
  const [params, setParams] = useSearchParams();
  const [tariff, setTariff] = useState<"tou" | "flat">("tou");
  const port = useApi(() => api.portfolioRecommendations());
  const selected = params.get("customer") ?? port.data?.items[0]?.customer_id ?? null;
  const recs = useApi(() => (selected ? api.recommendations(selected, tariff) : Promise.resolve(null)), [selected, tariff]);
  const opts = useApi(() => api.campaignOptions());

  if (port.loading) return <Loading />;
  if (port.error || !port.data) return <ErrorState message={port.error ?? ""} onRetry={port.reload} />;
  const t = port.data.totals;

  return (
    <div>
      <PageHeader title="No-wire DR recommendations"
        subtitle="Behavioural recommendations computed from each customer's meter history and declared appliances. No smart plug, sensor or automatic controller is required." />
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Kpi label="Peak reduction potential" value={fmt(t.peak_reduction_kw, 0)} unit="kW" tone="good" hint={`If all ${port.data.total_customers} customers followed all recommendations`} />
        <Kpi label="Energy shifted" value={fmt(t.energy_shifted_kwh_month / 1000, 2)} unit="MWh/month" hint="Consumed later — NOT a saving" icon={<ArrowRightLeft className="h-4 w-4" />} />
        <Kpi label="Energy avoided" value={fmt(t.energy_avoided_kwh_month / 1000, 2)} unit="MWh/month" tone="good" hint="Genuinely not consumed" icon={<Leaf className="h-4 w-4 text-emerald-600" />} />
        <Kpi label="Customer savings (ToU)" value={fmt(t.savings_month, 0)} unit="€/month" hint="Illustrative prices" />
      </div>

      <div className="mt-6 grid gap-6 xl:grid-cols-[380px_1fr]">
        <Card title="Customers ranked by peak-reduction potential" subtitle="Click a customer to see its recommendations">
          <div className="max-h-[720px] overflow-y-auto">
            <table className="w-full text-sm">
              <thead className="sticky top-0 bg-white text-left text-xs text-slate-500"><tr><th className="py-1">ID</th><th>Top action</th><th className="text-right">kW</th></tr></thead>
              <tbody>{port.data.items.map((i) => (
                <tr key={i.customer_id} onClick={() => setParams({ customer: i.customer_id })}
                  className={`cursor-pointer border-t border-slate-100 ${i.customer_id === selected ? "bg-navy-100" : "hover:bg-slate-50"}`}>
                  <td className="py-1.5 font-medium">{i.customer_id}<div className="text-[10px] font-normal text-slate-400">{i.segment}</div></td>
                  <td className="text-xs text-slate-600">{i.top_action ?? "—"}</td>
                  <td className="text-right font-medium">{fmt(i.peak_reduction_kw, 2)}</td>
                </tr>))}</tbody>
            </table>
          </div>
        </Card>

        <div className="space-y-6">
          {recs.loading ? <Loading /> : recs.error ? <ErrorState message={recs.error} /> : recs.data && (
            <Card title={`Recommendations for ${recs.data.customer_id}`}
              subtitle={`DR window ${recs.data.window} · computed over ${recs.data.n_days} days of history`}
              actions={<Segmented label="Tariff used for savings" value={tariff} onChange={setTariff}
                options={[{ value: "tou", label: "ToU prices" }, { value: "flat", label: "Flat price" }]} />}>
              <div className="mb-4 grid grid-cols-2 gap-3 md:grid-cols-4">
                <Kpi label="Peak reduction" value={fmt(recs.data.summary.peak_reduction_kw, 2)} unit="kW" tone="good" />
                <Kpi label="Shifted" value={fmt(recs.data.summary.energy_shifted_kwh_month, 0)} unit="kWh/mo" />
                <Kpi label="Avoided" value={fmt(recs.data.summary.energy_avoided_kwh_month, 0)} unit="kWh/mo" tone="good" />
                <Kpi label="Savings" value={eur(recs.data.summary.savings_month)} hint={tariff === "flat" ? "Shifting saves nothing on a flat price" : "per month"} />
              </div>
              {tariff === "flat" && <div className="mb-3"><Note tone="warning">Under a flat tariff, load shifting brings no bill saving: only avoided energy is rewarded. This is why dynamic pricing matters (IEA 2016, p.167).</Note></div>}
              <div className="space-y-3">
                {recs.data.recommendations.length ? recs.data.recommendations.map((r) => <RecommendationCard key={r.id} r={r} />)
                  : <Note>No significant peak-hour flexibility detected for this customer: no action recommended.</Note>}
              </div>
              <p className="mt-3 text-xs text-slate-500">{recs.data.summary.note} {recs.data.summary.co2_note}</p>
            </Card>
          )}
          {selected && opts.data && <BaselinePanel customer={selected} dates={opts.data.available_dates} />}
        </div>
      </div>
    </div>
  );
}
