import { NavLink, Outlet } from "react-router-dom";
import { useState } from "react";
import {
  Activity, BarChart3, BookOpen, Gauge, Lightbulb, Megaphone, Menu, MonitorSmartphone, Receipt, Users, X, Zap,
} from "lucide-react";

export const NAV = [
  { to: "/", label: "Overview", icon: Gauge },
  { to: "/analytics", label: "Consumption Analytics", icon: Activity },
  { to: "/segmentation", label: "Consumer Segmentation", icon: Users },
  { to: "/recommendations", label: "DR Recommendations", icon: Lightbulb },
  { to: "/campaigns", label: "Campaign Management", icon: Megaphone },
  { to: "/tariffs", label: "Tariff Simulator", icon: Receipt },
  { to: "/portal", label: "Customer Portal", icon: MonitorSmartphone },
  { to: "/impact", label: "Impact Evaluation", icon: BarChart3 },
  { to: "/technical", label: "Technical Information", icon: BookOpen },
];

export function Layout() {
  const [open, setOpen] = useState(false);
  return (
    <div className="flex min-h-full">
      <aside
        className={`fixed inset-y-0 left-0 z-30 w-64 transform bg-navy-900 text-slate-200 transition-transform lg:sticky lg:top-0 lg:h-screen lg:translate-x-0 ${open ? "translate-x-0" : "-translate-x-full"}`}
      >
        <div className="flex h-16 items-center gap-2 border-b border-white/10 px-5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-500/15">
            <Zap className="h-5 w-5 text-emerald-400" aria-hidden />
          </div>
          <div>
            <div className="text-sm font-semibold text-white">GridFlex DR</div>
            <div className="text-[11px] text-slate-400">No-wire Demand Response</div>
          </div>
          <button className="ml-auto lg:hidden" onClick={() => setOpen(false)} aria-label="Close menu"><X className="h-5 w-5" /></button>
        </div>
        <nav aria-label="Main navigation" className="space-y-0.5 p-3">
          {NAV.map(({ to, label, icon: Icon }, i) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              onClick={() => setOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors ${isActive ? "bg-white/10 font-medium text-white" : "text-slate-300 hover:bg-white/5 hover:text-white"}`}
            >
              <span className="w-4 text-[10px] text-slate-500">{i + 1}</span>
              <Icon className="h-4 w-4" aria-hidden />
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="absolute bottom-0 w-full border-t border-white/10 p-4 text-[11px] leading-relaxed text-slate-400">
          Academic prototype · Proj1 Demand Response.<br />All customer data is <strong className="text-slate-200">synthetic</strong>; prices are illustrative.
        </div>
      </aside>
      {open && <div className="fixed inset-0 z-20 bg-black/30 lg:hidden" onClick={() => setOpen(false)} />}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-10 flex h-16 items-center gap-3 border-b border-slate-200 bg-white/90 px-4 backdrop-blur lg:px-8">
          <button className="lg:hidden" onClick={() => setOpen(true)} aria-label="Open menu"><Menu className="h-5 w-5" /></button>
          <span className="rounded-full bg-amber-50 px-2.5 py-1 text-xs font-medium text-amber-800 ring-1 ring-amber-200">
            Synthetic demonstration data
          </span>
          <span className="hidden text-xs text-slate-500 sm:inline">Analyze → Segment → Target → Recommend → Engage → Measure → Improve</span>
        </header>
        <main className="mx-auto w-full max-w-[1400px] flex-1 p-4 lg:p-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
