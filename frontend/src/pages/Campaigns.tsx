import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { MessageSquare, Monitor, MonitorSmartphone, Play, Plus, Send, Trash2 } from "lucide-react";
import { api } from "../services/api";
import { useApi } from "../hooks/useApi";
import { Badge, Button, Card, ErrorState, Field, Kpi, Loading, Note, PageHeader, inputCls } from "../components/ui";
import { eur, fmt, pct, shortDate, titleCase } from "../lib/format";
import type { Campaign, CampaignOptions } from "../types";

export const CHANNEL_ICON: Record<string, typeof Monitor> = { in_home_display: Monitor, web_portal: MonitorSmartphone, chat: MessageSquare };

export function validateCampaign(f: { name: string; target_segments: string[]; event_dates: string[]; window_start_hour: number; window_end_hour: number; max_customers: number }) {
  const errors: Record<string, string> = {};
  if (f.name.trim().length < 3) errors.name = "Name must contain at least 3 characters.";
  if (!f.target_segments.length) errors.target_segments = "Select at least one target segment.";
  if (!f.event_dates.length) errors.event_dates = "Select at least one event day.";
  if (f.event_dates.length > 10) errors.event_dates = "At most 10 event days.";
  if (f.window_end_hour <= f.window_start_hour) errors.window = "The window must end after it starts.";
  else if (f.window_end_hour - f.window_start_hour > 8) errors.window = "The window can last at most 8 hours.";
  if (!(f.max_customers >= 1 && f.max_customers <= 1000)) errors.max_customers = "Between 1 and 1000.";
  return errors;
}

function CreateForm({ opts, onCreated }: { opts: CampaignOptions; onCreated: (c: Campaign) => void }) {
  const [f, setF] = useState({
    name: "Heat-wave evening peak", objective: "peak_reduction", mechanism: "ptr",
    incentive_value: opts.default_incentives.ptr as number | null,
    target_segments: opts.segments, window_start_hour: opts.suggested_window.window_start_hour,
    window_end_hour: opts.suggested_window.window_end_hour, event_dates: opts.suggested_event_dates, max_customers: 40,
  });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [apiError, setApiError] = useState<string | null>(null);
  const set = (k: string, v: unknown) => setF((s) => ({ ...s, [k]: v }));
  const toggle = (k: "target_segments" | "event_dates", v: string) =>
    setF((s) => ({ ...s, [k]: s[k].includes(v) ? s[k].filter((x) => x !== v) : [...s[k], v].sort() }));

  useEffect(() => {
    if (f.mechanism === "ptr") set("incentive_value", opts.default_incentives.ptr);
    else if (f.mechanism === "cpp") set("incentive_value", opts.default_incentives.cpp);
    else set("incentive_value", null);
  }, [f.mechanism, opts]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const errs = validateCampaign(f);
    setErrors(errs);
    if (Object.keys(errs).length) return;
    setBusy(true);
    setApiError(null);
    try {
      onCreated(await api.createCampaign(f));
    } catch (err) {
      setApiError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const err = (k: string) => errors[k] && <span role="alert" className="mt-1 block text-xs text-red-600">{errors[k]}</span>;
  return (
    <form onSubmit={submit} noValidate className="space-y-4" aria-label="Create campaign">
      <Field label="Campaign name"><input className={inputCls} value={f.name} onChange={(e) => set("name", e.target.value)} maxLength={120} aria-invalid={!!errors.name} />{err("name")}</Field>
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Objective"><select className={inputCls} value={f.objective} onChange={(e) => set("objective", e.target.value)}>
          {Object.entries(opts.objectives).map(([k, v]) => <option key={k} value={k} title={v}>{titleCase(k)}</option>)}</select></Field>
        <Field label="Mechanism"><select className={inputCls} value={f.mechanism} onChange={(e) => set("mechanism", e.target.value)}>
          {Object.entries(opts.mechanisms).map(([k, v]) => <option key={k} value={k} title={v}>{k === "tou" ? "Time-of-Use" : k === "cpp" ? "Critical Peak Pricing" : k === "ptr" ? "Peak-Time Rebate" : "Information only"}</option>)}</select></Field>
      </div>
      <p className="-mt-2 text-xs text-slate-500">{opts.objectives[f.objective]} · {opts.mechanisms[f.mechanism]}</p>
      {(f.mechanism === "ptr" || f.mechanism === "cpp") && (
        <Field label={f.mechanism === "ptr" ? "Rebate (€/kWh reduced below baseline)" : "Critical price (€/kWh during events)"} hint="Illustrative value">
          <input type="number" step="0.05" min={0} max={10} className={inputCls} value={f.incentive_value ?? ""} onChange={(e) => set("incentive_value", e.target.value === "" ? null : Number(e.target.value))} />
        </Field>
      )}
      <fieldset>
        <legend className="mb-1 text-xs font-medium text-slate-600">Target segments</legend>
        <div className="flex flex-wrap gap-1.5">
          {opts.segments.map((s) => (
            <label key={s} className={`cursor-pointer rounded-full border px-2.5 py-1 text-xs ${f.target_segments.includes(s) ? "border-navy-700 bg-navy-100 text-navy-900" : "border-slate-300 text-slate-600"}`}>
              <input type="checkbox" className="sr-only" checked={f.target_segments.includes(s)} onChange={() => toggle("target_segments", s)} />{s}
            </label>))}
        </div>{err("target_segments")}
      </fieldset>
      <div className="grid grid-cols-3 gap-3">
        <Field label="Window start"><select className={inputCls} value={f.window_start_hour} onChange={(e) => set("window_start_hour", Number(e.target.value))}>
          {Array.from({ length: 24 }, (_, h) => <option key={h} value={h}>{h}:00</option>)}</select></Field>
        <Field label="Window end"><select className={inputCls} value={f.window_end_hour} onChange={(e) => set("window_end_hour", Number(e.target.value))}>
          {Array.from({ length: 24 }, (_, h) => <option key={h + 1} value={h + 1}>{h + 1}:00</option>)}</select></Field>
        <Field label="Max customers"><input type="number" min={1} max={1000} className={inputCls} value={f.max_customers} onChange={(e) => set("max_customers", Number(e.target.value))} /></Field>
      </div>
      {err("window")}{err("max_customers")}
      <fieldset>
        <legend className="mb-1 text-xs font-medium text-slate-600">Event days <span className="font-normal text-slate-400">(suggested: highest-peak days)</span></legend>
        <div className="flex max-h-28 flex-wrap gap-1 overflow-y-auto">
          {opts.available_dates.map((d) => (
            <label key={d} className={`cursor-pointer rounded border px-1.5 py-0.5 text-[11px] ${f.event_dates.includes(d) ? "border-orange-500 bg-orange-50 text-orange-800" : "border-slate-200 text-slate-500"} ${opts.suggested_event_dates.includes(d) ? "font-semibold" : ""}`}>
              <input type="checkbox" className="sr-only" checked={f.event_dates.includes(d)} onChange={() => toggle("event_dates", d)} />{d.slice(5)}
            </label>))}
        </div>{err("event_dates")}
      </fieldset>
      {apiError && <ErrorState message={apiError} />}
      <Button type="submit" disabled={busy}><Plus className="h-4 w-4" />{busy ? "Targeting customers…" : "Create campaign & target customers"}</Button>
    </form>
  );
}

function CampaignDetail({ id, onChanged }: { id: number; onChanged: (deleted?: boolean) => void }) {
  const c = useApi(() => api.campaign(id), [id]);
  const notes = useApi(() => api.campaignNotifications(id), [id]);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  if (c.loading) return <Loading />;
  if (c.error || !c.data) return <ErrorState message={c.error ?? ""} />;
  const camp = c.data;
  const r = camp.results;

  async function simulate() {
    setBusy(true); setErr(null);
    try { await api.simulateCampaign(id); c.reload(); onChanged(); } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  }
  async function remove() {
    if (!window.confirm(`Delete campaign "${camp.name}" and its notifications?`)) return;
    await api.deleteCampaign(id); onChanged(true);
  }

  return (
    <div className="space-y-6">
      <Card title={camp.name} subtitle={`${titleCase(camp.objective)} · ${camp.mechanism.toUpperCase()}${camp.incentive_value != null ? ` (${camp.incentive_value} €/kWh)` : ""} · ${camp.window} · ${camp.event_dates.map(shortDate).join(", ")}`}
        actions={<div className="flex gap-2">
          <Button onClick={simulate} disabled={busy}><Play className="h-4 w-4" />{busy ? "Simulating…" : camp.status === "simulated" ? "Re-run simulation" : "Simulate consumer response"}</Button>
          <Button variant="danger" onClick={remove} aria-label="Delete campaign"><Trash2 className="h-4 w-4" /></Button></div>}>
        {err && <ErrorState message={err} />}
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <Kpi label="Targeted customers" value={camp.n_targets} hint={`of max ${camp.max_customers}; ranked by expected impact`} />
          <Kpi label="Expected reduction" value={fmt(camp.expected_reduction_kw, 1)} unit="kW" hint="Σ expected kW × participation probability" />
          <Kpi label="Status" value={<Badge tone={camp.status === "simulated" ? "green" : "blue"}>{titleCase(camp.status)}</Badge>} />
          <Kpi label="Segments" value={camp.target_segments.length} hint={camp.target_segments.join(", ")} />
        </div>
        {r && (
          <div className="mt-4 grid grid-cols-2 gap-3 md:grid-cols-5">
            <Kpi label="Participation" value={pct(r.participation_rate, 0)} hint={`${r.participants}/${r.targeted} (simulated)`} />
            <Kpi label="Peak reduction" value={fmt(r.peak_reduction_pct, 2)} unit="%" tone="good" hint={`${fmt(r.peak_before_kw, 0)} → ${fmt(r.peak_after_kw, 0)} kW`} />
            <Kpi label="Energy shifted" value={fmt(r.energy_shifted_kwh, 0)} unit="kWh" />
            <Kpi label="Energy avoided" value={fmt(r.energy_avoided_kwh, 0)} unit="kWh" tone="good" />
            <Kpi label="Customer savings" value={eur(r.customer_savings_total)} hint={r.ptr_rebates_paid ? `incl. ${eur(r.ptr_rebates_paid)} rebates` : undefined} />
          </div>
        )}
        {r && <div className="mt-3 text-right"><Link className="text-sm font-medium text-navy-700 hover:underline" to={`/impact?campaign=${camp.id}`}>Open full impact evaluation →</Link></div>}
      </Card>

      <Card title="Targeted customers" subtitle="Prioritised by expected impact × participation probability — not a broadcast">
        <div className="max-h-80 overflow-y-auto">
          <table className="w-full text-sm">
            <thead className="sticky top-0 bg-white text-left text-xs text-slate-500"><tr><th className="py-1">#</th><th>Customer</th><th>Segment</th><th>Channel</th><th>Top recommendation</th><th className="text-right">Exp. kW</th><th className="text-right">P(part.)</th>{r && <th className="text-right">Result</th>}</tr></thead>
            <tbody>{camp.targets!.map((t, i) => {
              const Icon = CHANNEL_ICON[t.channel] ?? MonitorSmartphone;
              return (
                <tr key={t.customer_id} className="border-t border-slate-100">
                  <td className="py-1.5 text-xs text-slate-400">{i + 1}</td>
                  <td className="font-medium"><Link className="text-navy-700 hover:underline" to={`/portal?customer=${t.customer_id}`}>{t.customer_id}</Link></td>
                  <td className="text-xs">{t.segment}</td>
                  <td className="text-xs"><span className="inline-flex items-center gap-1"><Icon className="h-3.5 w-3.5" />{titleCase(t.channel)}</span></td>
                  <td className="text-xs text-slate-600">{t.top_recommendation}</td>
                  <td className="text-right">{fmt(t.expected_reduction_kw, 2)}</td>
                  <td className="text-right">{pct(t.participation_probability, 0)}</td>
                  {r && <td className="text-right text-xs">{t.participated ? <Badge tone="green">−{fmt(t.result?.window_reduction_true_kwh, 1)} kWh</Badge> : <Badge>did not act</Badge>}</td>}
                </tr>);
            })}</tbody>
          </table>
        </div>
      </Card>

      <Card title="Personalised notifications" subtitle="One message per targeted customer, on the customer's own channel (simulated delivery — no external messaging service)">
        {notes.data ? (
          <ul className="max-h-72 space-y-2 overflow-y-auto">
            {notes.data.slice(0, 50).map((n) => {
              const Icon = CHANNEL_ICON[n.channel] ?? Send;
              return (
                <li key={n.id} className="rounded-lg border border-slate-200 p-3 text-sm">
                  <div className="flex items-center gap-2 text-xs text-slate-500"><Icon className="h-3.5 w-3.5" />{titleCase(n.channel)} → <strong className="text-slate-700">{n.customer_id}</strong></div>
                  <div className="mt-1 font-medium text-navy-900">{n.title}</div>
                  <p className="text-slate-600">{n.message}</p>
                </li>);
            })}
          </ul>
        ) : <Loading />}
      </Card>
    </div>
  );
}

export default function Campaigns() {
  const opts = useApi(() => api.campaignOptions());
  const list = useApi(() => api.campaigns());
  const [selected, setSelected] = useState<number | null>(null);
  useEffect(() => {
    if (selected == null && list.data?.length) setSelected(list.data[0].id);
  }, [list.data, selected]);

  return (
    <div>
      <PageHeader title="Campaign management" subtitle="Create a DR campaign, target the most promising customers of selected segments, send personalised recommendations and simulate their response." />
      <div className="grid gap-6 xl:grid-cols-[420px_1fr]">
        <div className="space-y-6">
          <Card title="New campaign">
            {opts.loading ? <Loading /> : opts.error ? <ErrorState message={opts.error} /> :
              <CreateForm opts={opts.data!} onCreated={(c) => { list.reload(); setSelected(c.id); }} />}
          </Card>
          <Card title="Campaigns">
            {list.data?.length ? (
              <ul className="space-y-1.5">
                {list.data.map((c) => (
                  <li key={c.id}>
                    <button type="button" onClick={() => setSelected(c.id)}
                      className={`w-full rounded-lg border px-3 py-2 text-left text-sm ${c.id === selected ? "border-navy-700 bg-navy-100" : "border-slate-200 hover:bg-slate-50"}`}>
                      <div className="flex items-center justify-between"><span className="font-medium">{c.name}</span><Badge tone={c.status === "simulated" ? "green" : "blue"}>{c.status}</Badge></div>
                      <div className="text-xs text-slate-500">{c.mechanism.toUpperCase()} · {c.n_targets} targets · {c.event_dates.length} event day(s)</div>
                    </button>
                  </li>))}
              </ul>
            ) : <Note>No campaign yet — create one above.</Note>}
          </Card>
        </div>
        <div>{selected != null ? <CampaignDetail key={selected} id={selected} onChanged={(deleted) => { list.reload(); if (deleted) setSelected(null); }} /> : <Note>Select or create a campaign.</Note>}</div>
      </div>
    </div>
  );
}
