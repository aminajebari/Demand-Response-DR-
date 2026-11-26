import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ReferenceArea, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Building2, Calculator, Globe2, ThumbsDown, ThumbsUp, User } from "lucide-react";
import { api } from "../services/api";
import { useApi } from "../hooks/useApi";
import { Button, Card, ChartTooltip, ErrorState, Field, Loading, Note, PageHeader, Segmented, axisProps, inputCls } from "../components/ui";
import { C, SERIES, eur, fmt, hourLabel } from "../lib/format";
import type { TariffSimulation } from "../types";

const KEYS = ["flat", "tou", "cpp", "ptr", "rtp"] as const;
const PARAM_LABELS: Record<string, string> = {
  price: "Price", off_peak: "Off-peak", shoulder: "Shoulder", peak: "Peak", base: "Base price", critical: "Critical price",
  max_events: "Max events", rebate: "Rebate", adder: "Network/retail adder", wholesale_floor: "Wholesale floor",
  wholesale_scale: "Wholesale scale", exponent: "Merit-order exponent",
};

export default function Tariffs() {
  const defaults = useApi(() => api.tariffs());
  const custs = useApi(() => api.customers({ sort: "id", order: "asc", limit: 1000 }));
  const segs = useApi(() => api.segmentation());
  const [scope, setScope] = useState<"customer" | "segment" | "portfolio">("customer");
  const [customer, setCustomer] = useState("C002");
  const [segment, setSegment] = useState("");
  const [resp, setResp] = useState(0.5);
  const [red, setRed] = useState(0.2);
  const [params, setParams] = useState<Record<string, Record<string, number>> | null>(null);
  const [focus, setFocus] = useState<(typeof KEYS)[number]>("tou");
  const [sim, setSim] = useState<TariffSimulation | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => { if (defaults.data && !params) setParams(structuredClone(defaults.data.defaults)); }, [defaults.data, params]);
  useEffect(() => { if (segs.data && !segment) setSegment(segs.data.profiles[0]?.label ?? ""); }, [segs.data, segment]);

  async function run() {
    setBusy(true); setErr(null);
    try {
      setSim(await api.simulateTariffs({
        scope, customer_id: scope === "customer" ? customer : undefined, segment: scope === "segment" ? segment : undefined,
        responsiveness: resp, reduction_share: red, params,
      }));
    } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  }
  // first simulation once defaults are loaded
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { if (params && !sim) run(); }, [params]);

  const bills = sim?.results.map((r) => ({ name: r.name.split(" (")[0], tariff: r.tariff, before: r.bill_before, after: r.bill_after })) ?? [];
  const prices = Array.from({ length: 24 }, (_, h) => Object.fromEntries([["hour", h], ...(sim?.results.map((r) => [r.tariff, r.price_curve_event_day?.[h] ?? r.price_curve_avg_day[h]]) ?? [])]));
  const f = sim?.results.find((r) => r.tariff === focus);
  const profile = f ? f.load_avg_day_before.map((v, h) => ({ hour: h, before: v, after: f.load_avg_day_after[h] })) : [];

  return (
    <div>
      <PageHeader title="Tariff simulator" subtitle="Compare business models — flat, Time-of-Use, Critical Peak Pricing, Peak-Time Rebate and Real-Time Pricing — and simulate how customers respond to each price signal."
        actions={<Note tone="warning">{defaults.data?.disclaimer ?? "Illustrative prices only."}</Note>} />
      <div className="grid gap-6 xl:grid-cols-[360px_1fr]">
        <Card title="Simulation settings">
          <div className="space-y-4">
            <Segmented label="Scope" value={scope} onChange={setScope}
              options={[{ value: "customer", label: "Customer" }, { value: "segment", label: "Segment" }, { value: "portfolio", label: "Portfolio" }]} />
            {scope === "customer" && (
              <Field label="Customer"><select aria-label="Customer" className={inputCls} value={customer} onChange={(e) => setCustomer(e.target.value)}>
                {custs.data?.items.map((c) => <option key={c.id} value={c.id}>{c.id} · {c.category} · {c.segment}</option>)}</select></Field>)}
            {scope === "segment" && (
              <Field label="Segment"><select aria-label="Segment" className={inputCls} value={segment} onChange={(e) => setSegment(e.target.value)}>
                {segs.data?.profiles.map((p) => <option key={p.label}>{p.label}</option>)}</select></Field>)}
            <Field label={`Customer responsiveness: ${Math.round(resp * 100)} %`} hint="0 % = nobody reacts; 100 % = flexible load fully used">
              <input aria-label="Responsiveness" type="range" min={0} max={1} step={0.05} value={resp} onChange={(e) => setResp(Number(e.target.value))} className="w-full accent-navy-900" />
            </Field>
            <Field label={`Share of response that is avoided (not shifted): ${Math.round(red * 100)} %`}>
              <input aria-label="Reduction share" type="range" min={0} max={1} step={0.05} value={red} onChange={(e) => setRed(Number(e.target.value))} className="w-full accent-navy-900" />
            </Field>
            <details>
              <summary className="cursor-pointer text-sm font-medium text-navy-800">Tariff parameters (€/kWh)</summary>
              {params && KEYS.map((k) => (
                <fieldset key={k} className="mt-3">
                  <legend className="text-xs font-semibold uppercase text-slate-500">{k}</legend>
                  <div className="mt-1 grid grid-cols-2 gap-2">
                    {Object.entries(params[k]).map(([pk, pv]) => (
                      <Field key={pk} label={PARAM_LABELS[pk] ?? pk}>
                        <input type="number" step="0.01" min={0} className={inputCls} value={pv}
                          onChange={(e) => setParams({ ...params, [k]: { ...params[k], [pk]: Number(e.target.value) } })} />
                      </Field>))}
                  </div>
                </fieldset>))}
            </details>
            <Button onClick={run} disabled={busy || !params}><Calculator className="h-4 w-4" />{busy ? "Simulating…" : "Run simulation"}</Button>
            {err && <ErrorState message={err} />}
            {sim && <p className="text-xs text-slate-500">CPP/PTR event days: {sim.event_dates.join(", ")} (highest-peak days), window 17–22 h. {sim.n_customers} customer(s).</p>}
          </div>
        </Card>

        <div className="space-y-6">
          {!sim ? <Loading /> : (
            <>
              <Card title="Bill comparison for the simulated month" subtitle="Before = current habits; after = with the simulated response to each price signal">
                <ResponsiveContainer width="100%" height={260}>
                  <BarChart data={bills} margin={{ left: 10, right: 8 }} barGap={2}>
                    <CartesianGrid stroke={C.grid} vertical={false} />
                    <XAxis dataKey="name" {...axisProps} />
                    <YAxis {...axisProps} unit=" €" width={80} />
                    <Tooltip content={<ChartTooltip unit="€" />} />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Bar isAnimationActive={false} dataKey="before" name="Bill without response" fill={C.baseline} radius={[4, 4, 0, 0]} />
                    <Bar isAnimationActive={false} dataKey="after" name="Bill with response" fill={C.after} radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </Card>

              <Card title="Benefits by stakeholder" subtitle="Consumer, utility (supplier) and system views are kept separate">
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead className="text-left text-xs text-slate-500"><tr>
                      <th className="py-1">Tariff</th>
                      <th className="text-right"><User className="mr-1 inline h-3 w-3" />Consumer savings</th>
                      <th className="text-right">vs flat bill</th>
                      <th className="text-right"><Building2 className="mr-1 inline h-3 w-3" />Utility procurement Δ</th>
                      <th className="text-right"><Globe2 className="mr-1 inline h-3 w-3" />System peak Δ</th>
                      <th className="text-right">Load factor</th>
                      <th className="text-right">Shifted / avoided</th></tr></thead>
                    <tbody>{sim.results.map((r) => (
                      <tr key={r.tariff} onClick={() => setFocus(r.tariff)} className={`cursor-pointer border-t border-slate-100 ${focus === r.tariff ? "bg-navy-100" : "hover:bg-slate-50"}`}>
                        <td className="py-2 font-medium">{r.name}</td>
                        <td className="text-right">{eur(r.consumer_savings)} <span className="text-xs text-slate-400">({fmt(r.consumer_savings_pct, 1)} %)</span></td>
                        <td className="text-right">{r.bill_after_vs_flat > 0 ? "+" : ""}{eur(r.bill_after_vs_flat)}</td>
                        <td className="text-right">{eur(r.utility_cost_change)}</td>
                        <td className="text-right">−{fmt(r.system_peak_reduction_pct, 2)} %</td>
                        <td className="text-right">{fmt(r.system_load_factor_before, 3)} → {fmt(r.system_load_factor_after, 3)}</td>
                        <td className="text-right">{fmt(r.energy_shifted_kwh, 0)} / {fmt(r.energy_reduced_kwh, 0)} kWh</td>
                      </tr>))}</tbody>
                  </table>
                </div>
                <ul className="mt-3 space-y-1 text-xs text-slate-500">
                  {Object.entries(sim.benefit_views).map(([k, v]) => <li key={k}><strong className="capitalize text-slate-700">{k}:</strong> {v}</li>)}
                </ul>
                {sim.results.find((r) => r.tariff === "ptr")?.ptr_rebate_without_response ? (
                  <Note tone="warning">PTR: {eur(sim.results.find((r) => r.tariff === "ptr")!.ptr_rebate_without_response)} of rebates would be paid even with NO behaviour change, only because of baseline noise — the baseline risk highlighted by IEA (2016, p.169).</Note>
                ) : null}
              </Card>

              <div className="grid gap-6 lg:grid-cols-2">
                <Card title="Hourly price curves" subtitle={`Prices on event day ${sim.event_dates[0]} (€/kWh)`}>
                  <ResponsiveContainer width="100%" height={260}>
                    <LineChart data={prices} margin={{ left: 0, right: 8 }}>
                      <CartesianGrid stroke={C.grid} vertical={false} />
                      <XAxis dataKey="hour" {...axisProps} tickFormatter={(h) => `${h}h`} />
                      <YAxis {...axisProps} width={50} />
                      <Tooltip content={<ChartTooltip unit="€/kWh" labelFormatter={(h: number) => hourLabel(h)} />} />
                      <Legend wrapperStyle={{ fontSize: 12 }} />
                      {sim.results.map((r, i) => (
                        <Line isAnimationActive={false} key={r.tariff} type="stepAfter" dataKey={r.tariff} name={r.name.split(" (")[0]} stroke={SERIES[i]} dot={false}
                          strokeWidth={focus === r.tariff ? 3 : 1.5} strokeOpacity={focus === r.tariff ? 1 : 0.6} />))}
                    </LineChart>
                  </ResponsiveContainer>
                </Card>
                <Card title={`Average daily profile under ${f?.name}`} subtitle="Original consumption vs response to the price signal (kW)">
                  <ResponsiveContainer width="100%" height={260}>
                    <LineChart data={profile} margin={{ left: 0, right: 8 }}>
                      <CartesianGrid stroke={C.grid} vertical={false} />
                      <ReferenceArea x1={17} x2={21} fill={C.serious} fillOpacity={0.12} />
                      <XAxis dataKey="hour" {...axisProps} tickFormatter={(h) => `${h}h`} />
                      <YAxis {...axisProps} unit=" kW" width={70} />
                      <Tooltip content={<ChartTooltip unit="kW" labelFormatter={(h: number) => hourLabel(h)} />} />
                      <Legend wrapperStyle={{ fontSize: 12 }} />
                      <Line isAnimationActive={false} dataKey="before" name="Original" stroke={C.baseline} strokeWidth={2} dot={false} />
                      <Line isAnimationActive={false} dataKey="after" name="With response" stroke={C.after} strokeWidth={2} dot={false} />
                    </LineChart>
                  </ResponsiveContainer>
                </Card>
              </div>

              {f && (
                <Card title={f.name} subtitle={f.mechanism}>
                  <div className="grid gap-4 md:grid-cols-2">
                    <div><h3 className="mb-1 flex items-center gap-1 text-xs font-semibold text-emerald-700"><ThumbsUp className="h-3.5 w-3.5" />Advantages</h3>
                      <ul className="list-disc space-y-1 pl-5 text-sm text-slate-700">{f.advantages.map((a) => <li key={a}>{a}</li>)}</ul></div>
                    <div><h3 className="mb-1 flex items-center gap-1 text-xs font-semibold text-orange-700"><ThumbsDown className="h-3.5 w-3.5" />Disadvantages</h3>
                      <ul className="list-disc space-y-1 pl-5 text-sm text-slate-700">{f.disadvantages.map((a) => <li key={a}>{a}</li>)}</ul></div>
                  </div>
                </Card>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
