import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ReferenceArea, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AlertTriangle, Bell, Bot, CheckCircle2, Lightbulb, MessageSquare, Monitor, MonitorSmartphone, Send, User } from "lucide-react";
import { api } from "../services/api";
import { useApi } from "../hooks/useApi";
import { Badge, Card, ChartTooltip, ErrorState, Field, Kpi, Loading, Note, PageHeader, axisProps, inputCls } from "../components/ui";
import { C, eur, fmt, hourLabel, pct, titleCase } from "../lib/format";

type Tab = "display" | "portal" | "chat";

function InHomeDisplay({ id }: { id: string }) {
  const [hour, setHour] = useState(18);
  const d = useApi(() => api.display(id, hour), [id, hour]);
  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_300px]">
      <div className="rounded-2xl border-8 border-slate-800 bg-navy-950 p-6 text-slate-100 shadow-xl" aria-label="Simulated in-home display">
        {d.loading && !d.data ? <Loading /> : d.error ? <ErrorState message={d.error} /> : d.data && (
          <>
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>In-home display · {id}</span><span>Simulated clock {d.data.simulated_time.replace("T", " ").slice(0, 16)}</span>
            </div>
            {d.data.peak_warning.active ? (
              <div role="alert" className="mt-4 flex items-center gap-3 rounded-xl bg-amber-400/15 p-3 text-amber-200 ring-1 ring-amber-400/40">
                <AlertTriangle className="h-6 w-6 text-amber-300" aria-hidden /><div><div className="font-semibold">Peak hours now ({d.data.peak_warning.window})</div><div className="text-sm">Electricity is most expensive and the grid most loaded. Postpone flexible appliances.</div></div>
              </div>
            ) : d.data.peak_warning.starts_in_hours != null ? (
              <div className="mt-4 flex items-center gap-3 rounded-xl bg-sky-400/10 p-3 text-sky-200 ring-1 ring-sky-400/30">
                <Bell className="h-5 w-5" aria-hidden />Peak period starts in {d.data.peak_warning.starts_in_hours} h ({d.data.peak_warning.window}). Good time to run appliances now.
              </div>
            ) : (
              <div className="mt-4 flex items-center gap-3 rounded-xl bg-emerald-400/10 p-3 text-emerald-200 ring-1 ring-emerald-400/30">
                <CheckCircle2 className="h-5 w-5" aria-hidden />Off-peak: good time for flexible consumption.
              </div>
            )}
            <div className="mt-6 grid grid-cols-3 gap-4">
              <div><div className="text-xs text-slate-400">Now</div><div className="text-4xl font-semibold text-white">{fmt(d.data.current_kw, 2)}<span className="ml-1 text-base text-slate-400">kW</span></div></div>
              <div><div className="text-xs text-slate-400">Usual at this hour</div><div className="text-2xl font-semibold">{fmt(d.data.typical_kw_this_hour, 2)} kW</div></div>
              <div><div className="text-xs text-slate-400">Today so far</div><div className="text-2xl font-semibold">{fmt(d.data.today_kwh_so_far, 1)} kWh</div></div>
            </div>
            <div className="mt-4 h-36">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={d.data.last_24h} margin={{ left: -20, right: 4 }}>
                  <XAxis dataKey="timestamp" tick={{ fill: "#94a3b8", fontSize: 10 }} tickFormatter={(v: string) => v.slice(11, 13) + "h"} stroke="#334155" minTickGap={30} />
                  <YAxis tick={{ fill: "#94a3b8", fontSize: 10 }} stroke="#334155" />
                  <Tooltip content={<ChartTooltip unit="kW" labelFormatter={(v: string) => v.slice(11, 16)} />} />
                  <Area isAnimationActive={false} dataKey="kw" name="Consumption" stroke="#6aabf1" fill="#338ced" fillOpacity={0.3} strokeWidth={2} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
            {d.data.recommendation && (
              <div className="mt-4 rounded-xl bg-white/5 p-3">
                <div className="flex items-center gap-2 text-sm font-semibold text-emerald-300"><Lightbulb className="h-4 w-4" />{d.data.recommendation.title}</div>
                <p className="mt-1 text-sm text-slate-300">{d.data.recommendation.action}</p>
                <p className="mt-1 text-xs text-slate-400">Potential saving with all your tips: {eur(d.data.potential_savings_month)} / month (ToU, illustrative)</p>
              </div>
            )}
            {d.data.latest_campaign_message && (
              <div className="mt-3 rounded-xl bg-amber-400/10 p-3 text-sm text-amber-100"><Bell className="mr-1 inline h-4 w-4" />{d.data.latest_campaign_message.title}</div>
            )}
          </>
        )}
      </div>
      <Card title="Simulation clock" subtitle="The display shows the last day of the dataset at the chosen hour (not the real time)">
        <Field label={`Hour: ${hourLabel(hour)}`}><input aria-label="Simulated hour" type="range" min={0} max={23} value={hour} onChange={(e) => setHour(Number(e.target.value))} className="w-full accent-navy-900" /></Field>
        <Note>Uses the customer's existing meter data. If the customer has no physical display, the same content is shown in the web portal — no new equipment is installed.</Note>
      </Card>
    </div>
  );
}

function WebPortal({ id }: { id: string }) {
  const s = useApi(() => api.portalSummary(id), [id]);
  const avg = useApi(() => api.consumption(id, "average_day"), [id]);
  const notes = useApi(() => api.portalNotifications(id), [id]);
  if (s.loading) return <Loading />;
  if (s.error || !s.data) return <ErrorState message={s.error ?? ""} />;
  const d = s.data;
  const bills = d.tariffs.map((t) => ({ name: t.name.split(" (")[0], bill: t.bill_after }));
  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Kpi label="Your profile" value={<span className="text-base">{d.segment ?? "–"}</span>} hint={titleCase(d.customer.category)} />
        <Kpi label="Average use" value={fmt(d.features.daily_kwh, 1)} unit="kWh/day" />
        <Kpi label="Used in peak hours" value={pct(d.features.peak_kwh_share, 0)} tone="warning" hint="17:00–22:00" />
        <Kpi label="Possible savings" value={eur(d.recommendations.summary.savings_month)} tone="good" hint="per month with all tips (ToU)" />
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="My typical day" subtitle="Average consumption per hour">
          {avg.data ? (
            <ResponsiveContainer width="100%" height={220}>
              <LineChart data={avg.data.points} margin={{ left: 0, right: 8 }}>
                <CartesianGrid stroke={C.grid} vertical={false} />
                <ReferenceArea x1={17} x2={21} fill={C.serious} fillOpacity={0.12} />
                <XAxis dataKey="hour" {...axisProps} tickFormatter={(h) => `${h}h`} />
                <YAxis {...axisProps} unit=" kW" width={60} />
                <Tooltip content={<ChartTooltip unit="kW" labelFormatter={(h: number) => hourLabel(h)} />} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Line isAnimationActive={false} dataKey="weekday_kw" name="Me (weekday)" stroke={C.baseline} strokeWidth={2} dot={false} />
                <Line isAnimationActive={false} dataKey="segment_avg_kw" name="Similar customers" stroke={C.muted} strokeDasharray="4 3" strokeWidth={2} dot={false} />
              </LineChart>
            </ResponsiveContainer>
          ) : <Loading />}
        </Card>
        <Card title="Compare tariff options" subtitle="Estimated bill for the month with a moderate response (illustrative prices)">
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={bills} layout="vertical" margin={{ left: 10, right: 16 }}>
              <CartesianGrid stroke={C.grid} horizontal={false} />
              <XAxis type="number" {...axisProps} unit=" €" />
              <YAxis type="category" dataKey="name" {...axisProps} width={150} />
              <Tooltip content={<ChartTooltip unit="€" />} />
              <Bar isAnimationActive={false} dataKey="bill" name="Estimated bill" fill={C.baseline} radius={[0, 4, 4, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </Card>
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="My recommendations">
          <ul className="space-y-3">
            {d.recommendations.recommendations.map((r) => (
              <li key={r.id} className="rounded-lg border border-slate-200 p-3">
                <div className="flex items-center gap-2 text-sm font-semibold text-navy-900"><Lightbulb className="h-4 w-4 text-emerald-600" />{r.title}</div>
                <p className="mt-1 text-sm text-slate-600">{r.explanation}</p>
                <div className="mt-1 text-xs text-slate-500">≈ {eur(r.savings_month)} / month · {r.type === "load_shifting" ? `${fmt(r.energy_shifted_kwh_month, 0)} kWh moved` : r.type === "energy_reduction" ? `${fmt(r.energy_avoided_kwh_month, 0)} kWh saved` : `${fmt(r.peak_reduction_kw, 2)} kW less at peak`}</div>
              </li>))}
            {!d.recommendations.recommendations.length && <Note>Your consumption is already well balanced.</Note>}
          </ul>
        </Card>
        <div className="space-y-6">
          <Card title="Messages from your energy provider" subtitle="Only targeted messages linked to a campaign">
            {notes.data?.length ? (
              <ul className="space-y-2">{notes.data.map((n) => (
                <li key={n.id} className="rounded-lg bg-slate-50 p-3 text-sm"><div className="font-medium text-navy-900">{n.title}</div><p className="text-slate-600">{n.message}</p></li>))}
              </ul>
            ) : <p className="text-sm text-slate-500">No message yet. You will be contacted only for campaigns relevant to your profile.</p>}
          </Card>
          <Card title="Savings tracking" subtitle="Results of the DR events you were invited to (simulated)">
            {d.campaign_history.length ? (
              <table className="w-full text-sm"><thead className="text-left text-xs text-slate-500"><tr><th>Campaign</th><th>Took part</th><th className="text-right">Peak energy reduced</th><th className="text-right">Savings</th></tr></thead>
                <tbody>{d.campaign_history.map((h) => (
                  <tr key={h.campaign_id} className="border-t border-slate-100"><td className="py-1.5">#{h.campaign_id}</td>
                    <td>{h.participated == null ? <Badge>pending</Badge> : h.participated ? <Badge tone="green">yes</Badge> : <Badge>no</Badge>}</td>
                    <td className="text-right">{h.window_reduction_kwh != null ? `${fmt(h.window_reduction_kwh, 1)} kWh` : "–"}</td>
                    <td className="text-right">{h.savings != null ? eur(h.savings) : "–"}</td></tr>))}</tbody></table>
            ) : <p className="text-sm text-slate-500">You have not been invited to a DR event yet.</p>}
          </Card>
        </div>
      </div>
    </div>
  );
}

interface Msg { from: "user" | "bot"; text: string; sources?: string[] }

function Chat({ id, initialQuestion }: { id: string; initialQuestion?: string | null }) {
  const [msgs, setMsgs] = useState<Msg[]>([{ from: "bot", text: `Hello ${id}! I am your energy assistant. Ask me about your bill, your appliances or Demand Response.` }]);
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const [suggestions, setSuggestions] = useState<string[]>([
    "Why is my electricity bill high?", "When should I use my washing machine?", "How can I reduce my peak consumption?",
    "What is Demand Response?", "How much could I save by shifting my consumption?",
  ]);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView?.({ behavior: "smooth" }); }, [msgs]);
  // deep link: /portal?tab=chat&ask=<question> asks the question once on load
  const asked = useRef(false);
  useEffect(() => {
    if (initialQuestion && !asked.current) { asked.current = true; ask(initialQuestion); }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialQuestion]);

  async function ask(text: string) {
    const question = text.trim();
    if (!question || busy) return;
    setMsgs((m) => [...m, { from: "user", text: question }]);
    setQ("");
    setBusy(true);
    try {
      const a = await api.chat(id, question);
      setMsgs((m) => [...m, { from: "bot", text: a.answer, sources: a.sources }]);
      setSuggestions(a.suggestions);
    } catch (e) {
      setMsgs((m) => [...m, { from: "bot", text: `Sorry, an error occurred: ${(e as Error).message}` }]);
    } finally { setBusy(false); }
  }

  return (
    <Card title="Personal energy assistant" subtitle="Rule-based and deterministic — no external AI service, answers use your own data">
      <div className="h-[420px] space-y-3 overflow-y-auto rounded-lg bg-slate-50 p-4" aria-live="polite">
        {msgs.map((m, i) => (
          <div key={i} className={`flex gap-2 ${m.from === "user" ? "justify-end" : ""}`}>
            {m.from === "bot" && <Bot className="mt-1 h-5 w-5 shrink-0 text-navy-700" aria-hidden />}
            <div className={`max-w-[80%] whitespace-pre-line rounded-2xl px-3 py-2 text-sm ${m.from === "user" ? "bg-navy-900 text-white" : "bg-white text-slate-700 shadow-sm"}`}>
              {m.text}
              {m.sources?.length ? <div className="mt-1 text-[11px] text-slate-400">Source: {m.sources.join("; ")}</div> : null}
            </div>
            {m.from === "user" && <User className="mt-1 h-5 w-5 shrink-0 text-slate-400" aria-hidden />}
          </div>
        ))}
        {busy && <div className="text-xs text-slate-400">Assistant is typing…</div>}
        <div ref={end} />
      </div>
      <div className="mt-3 flex flex-wrap gap-1.5">
        {suggestions.map((s) => <button key={s} type="button" onClick={() => ask(s)} className="rounded-full border border-slate-300 bg-white px-2.5 py-1 text-xs text-slate-600 hover:border-navy-700">{s}</button>)}
      </div>
      <form className="mt-3 flex gap-2" onSubmit={(e) => { e.preventDefault(); ask(q); }}>
        <input aria-label="Your question" className={inputCls} value={q} onChange={(e) => setQ(e.target.value)} placeholder="Ask a question…" maxLength={500} />
        <button type="submit" disabled={busy || !q.trim()} className="rounded-lg bg-navy-900 px-3 text-white disabled:bg-slate-300" aria-label="Send"><Send className="h-4 w-4" /></button>
      </form>
    </Card>
  );
}

export default function Portal() {
  const [params, setParams] = useSearchParams();
  const id = params.get("customer") ?? "C002";
  const tab = (params.get("tab") as Tab) ?? "display";
  const custs = useApi(() => api.customers({ sort: "id", order: "asc", limit: 1000 }));
  const set = (k: string, v: string) => { const p = new URLSearchParams(params); p.set(k, v); setParams(p); };
  const tabs: { k: Tab; label: string; icon: typeof Monitor }[] = [
    { k: "display", label: "In-home display", icon: Monitor }, { k: "portal", label: "Web portal", icon: MonitorSmartphone }, { k: "chat", label: "Chat assistant", icon: MessageSquare },
  ];
  return (
    <div>
      <PageHeader title="Customer portal — digital channels"
        subtitle="What a targeted customer sees. These are simulated interfaces: no physical device or external messaging service is connected."
        actions={<Field label="View as customer"><select aria-label="Customer" className={inputCls + " w-64!"} value={id} onChange={(e) => set("customer", e.target.value)}>
          {custs.data?.items.map((c) => <option key={c.id} value={c.id}>{c.id} · {c.category} · {c.segment}</option>)}</select></Field>} />
      <div role="tablist" className="mb-6 flex gap-1 border-b border-slate-200">
        {tabs.map(({ k, label, icon: Icon }) => (
          <button key={k} role="tab" aria-selected={tab === k} onClick={() => set("tab", k)}
            className={`-mb-px flex items-center gap-2 border-b-2 px-4 py-2 text-sm font-medium ${tab === k ? "border-navy-900 text-navy-900" : "border-transparent text-slate-500 hover:text-slate-700"}`}>
            <Icon className="h-4 w-4" />{label}
          </button>))}
      </div>
      {tab === "display" && <InHomeDisplay id={id} />}
      {tab === "portal" && <WebPortal id={id} />}
      {tab === "chat" && <Chat key={id} id={id} initialQuestion={params.get("ask")} />}
    </div>
  );
}
