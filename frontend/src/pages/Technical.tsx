import { useState } from "react";
import { Database, ExternalLink, FileUp, RefreshCw, Server, ShieldCheck, Workflow } from "lucide-react";
import { api } from "../services/api";
import { useApi } from "../hooks/useApi";
import { Badge, Button, Card, ErrorState, Field, Loading, Note, PageHeader, inputCls } from "../components/ui";
import { titleCase } from "../lib/format";

const LAYERS = [
  { name: "React + TypeScript dashboard", items: ["9 pages", "Recharts visualisations", "Simulated IHD / portal / chat"], icon: Workflow },
  { name: "FastAPI REST API", items: ["Pydantic validation", "API-key protection of writes", "OpenAPI docs at /docs"], icon: Server },
  { name: "Services (Python)", items: ["Generator & cleaning", "Features & K-Means", "Baseline · Recommendations", "Tariffs · Campaigns · Chat"], icon: Workflow },
  { name: "SQLAlchemy + SQLite", items: ["Customers, readings, weather", "Segmentation runs", "Campaigns, targets, notifications"], icon: Database },
];

function DataManagement() {
  const [n, setN] = useState(100);
  const [days, setDays] = useState(30);
  const [seed, setSeed] = useState(42);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  async function regenerate() {
    if (!window.confirm("Regenerate the dataset? All campaigns and segmentation runs will be replaced.")) return;
    setBusy(true); setErr(null); setMsg(null);
    try {
      const r = await api.generate({ n_customers: n, n_days: days, seed });
      setMsg(`Generated ${r.quality_report.customers} customers × ${r.quality_report.hours} hours; ${r.quality_report.imputed_cells} cells imputed. Segmentation re-run.`);
    } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  }
  async function upload(file: File | undefined) {
    if (!file) return;
    setBusy(true); setErr(null); setMsg(null);
    try {
      const r = await api.importCsv(file);
      setMsg(`Imported ${r.quality_report.customers} customers × ${r.quality_report.hours} hours (${r.quality_report.imputed_cells} cells imputed).`);
    } catch (e) { setErr((e as Error).message); } finally { setBusy(false); }
  }

  return (
    <Card title="Data management" subtitle="Regenerate the synthetic dataset or import your own hourly readings">
      <div className="grid gap-3 sm:grid-cols-3">
        <Field label="Customers (10–1000)"><input type="number" min={10} max={1000} className={inputCls} value={n} onChange={(e) => setN(Number(e.target.value))} /></Field>
        <Field label="Days (14–90)"><input type="number" min={14} max={90} className={inputCls} value={days} onChange={(e) => setDays(Number(e.target.value))} /></Field>
        <Field label="Random seed"><input type="number" min={0} className={inputCls} value={seed} onChange={(e) => setSeed(Number(e.target.value))} /></Field>
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        <Button onClick={regenerate} disabled={busy}><RefreshCw className="h-4 w-4" />{busy ? "Working…" : "Regenerate dataset"}</Button>
        <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50">
          <FileUp className="h-4 w-4" />Import CSV<input type="file" accept=".csv,text/csv" className="sr-only" onChange={(e) => upload(e.target.files?.[0])} />
        </label>
      </div>
      <p className="mt-2 text-xs text-slate-500">CSV format (long): <code>customer_id,timestamp,energy_kwh[,category]</code> — hourly kWh. Max 20 MB.</p>
      {msg && <div className="mt-3"><Note>{msg}</Note></div>}
      {err && <div className="mt-3"><ErrorState message={err} /></div>}
    </Card>
  );
}

export default function Technical() {
  const info = useApi(() => api.systemInfo());
  const d = info.data as Record<string, any> | null; // eslint-disable-line @typescript-eslint/no-explicit-any
  return (
    <div>
      <PageHeader title="Technical information" subtitle="Architecture, configuration, modelling assumptions and sources of the platform." />
      <Card title="Architecture">
        <div className="grid gap-3 md:grid-cols-4">
          {LAYERS.map(({ name, items, icon: Icon }, i) => (
            <div key={name} className="relative rounded-lg border border-slate-200 bg-slate-50 p-3">
              <div className="flex items-center gap-2 text-sm font-semibold text-navy-900"><Icon className="h-4 w-4" />{name}</div>
              <ul className="mt-2 space-y-0.5 text-xs text-slate-600">{items.map((x) => <li key={x}>• {x}</li>)}</ul>
              {i < LAYERS.length - 1 && <span className="absolute -right-3 top-1/2 hidden text-slate-400 md:block">→</span>}
            </div>))}
        </div>
        <p className="mt-3 text-xs text-slate-500">Data flow: hourly readings → validation & cleaning → features → clustering → recommendations → targeting & notifications → simulated response → baseline-based measurement. <a className="inline-flex items-center gap-1 font-medium text-navy-700 hover:underline" href="/docs" target="_blank" rel="noreferrer">OpenAPI documentation <ExternalLink className="h-3 w-3" /></a></p>
      </Card>

      <div className="mt-6 grid gap-6 xl:grid-cols-2">
        <DataManagement />
        <Card title="Runtime" subtitle="Reported by the backend">
          {info.loading ? <Loading /> : info.error ? <ErrorState message={info.error} /> : d && (
            <dl className="grid grid-cols-2 gap-y-1.5 text-sm">
              {Object.entries(d.versions as Record<string, string>).map(([k, v]) => <div key={k} className="contents"><dt className="text-slate-500">{k}</dt><dd className="font-medium">{v}</dd></div>)}
              <dt className="text-slate-500">Database</dt><dd className="font-medium">{d.database}</dd>
              <dt className="text-slate-500">Access control</dt><dd className="font-medium">{d.auth_mode}</dd>
              <dt className="text-slate-500">Random seed</dt><dd className="font-medium">{d.random_seed}</dd>
              <dt className="text-slate-500">Emission factor</dt><dd className="font-medium">{d.emission_factor_kg_per_kwh ?? "not configured (CO₂ not estimated)"}</dd>
              <dt className="text-slate-500">Units</dt><dd className="font-medium">{d.units.energy} (energy) · {d.units.power} (power)</dd>
            </dl>
          )}
        </Card>
      </div>

      {d && (
        <Card className="mt-6" title="Modelling assumptions (illustrative, configurable in backend/app/core/domain.py)">
          <div className="grid gap-6 lg:grid-cols-3">
            <div>
              <h3 className="mb-1 text-xs font-semibold uppercase text-slate-500">Flexible fraction by category</h3>
              <ul className="text-sm">{Object.entries(d.assumptions.flex_base_fraction).map(([k, v]) => <li key={k}>{titleCase(k)}: {String(v)}</li>)}</ul>
              <h3 className="mt-3 mb-1 text-xs font-semibold uppercase text-slate-500">Bonus per declared appliance</h3>
              <ul className="text-sm">{Object.entries(d.assumptions.flex_appliance_bonus).map(([k, v]) => <li key={k}>{titleCase(k.replace("has_", ""))}: +{String(v)}</li>)}</ul>
            </div>
            <div>
              <h3 className="mb-1 text-xs font-semibold uppercase text-slate-500">Recommendation engine</h3>
              <ul className="text-sm">{Object.entries(d.assumptions.recommendation).map(([k, v]) => <li key={k}>{titleCase(k)}: {String(v)}</li>)}</ul>
            </div>
            <div>
              <h3 className="mb-1 text-xs font-semibold uppercase text-slate-500">Participation probability (campaign simulator)</h3>
              <ul className="text-sm">{Object.entries(d.assumptions.participation_probability).map(([k, v]) => <li key={k}>{k.toUpperCase()}: {String(v)}</li>)}</ul>
            </div>
          </div>
        </Card>
      )}

      <div className="mt-6 grid gap-6 xl:grid-cols-2">
        <Card title="Security & data governance">
          <ul className="space-y-2 text-sm text-slate-700">
            <li className="flex gap-2"><ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />Data minimisation: pseudonymous IDs, no name/address/payment data.</li>
            <li className="flex gap-2"><ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />Opt-in respected: customers without consent are never targeted (IEA 2016, p.158).</li>
            <li className="flex gap-2"><ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />Write endpoints protected by an API key when <code>DR_API_KEY</code> is set; secrets only in environment variables.</li>
            <li className="flex gap-2"><ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />Input validation (Pydantic), upload size limit, restrictive CORS, security headers.</li>
            <li className="flex gap-2"><ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />Ground-truth archetypes of the synthetic generator are never exposed by operational endpoints.</li>
          </ul>
          <Note tone="warning">Prototype limitation: no user accounts / role-based access; the customer portal is not authenticated. A production system would need per-customer authentication and audit logs.</Note>
        </Card>
        <Card title="Sources">
          <ul className="space-y-2 text-sm text-slate-700">
            <li><Badge tone="blue">Primary</Badge> IEA (2016), <em>Re-powering Markets: Market design and regulation during the transition to low-carbon power systems</em>, Chapter 6 "Demand response", pp.153–172, OECD/IEA, Paris.</li>
            <li><Badge>Complement</Badge> Accenture (2015), <em>The New Energy Consumer: Unleashing Business Value in a Digital World</em>.</li>
          </ul>
          <p className="mt-3 text-xs text-slate-500">Analyses: <code>docs/research/IEA_CHAPTER_6_ANALYSIS.md</code>, <code>docs/research/ACCENTURE_REPORT_ANALYSIS.md</code>. All numbers shown in the application come from the synthetic dataset and the documented assumptions, not from the reports.</p>
        </Card>
      </div>
    </div>
  );
}
