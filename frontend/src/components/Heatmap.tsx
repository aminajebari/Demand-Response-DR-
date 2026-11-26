import { useState } from "react";
import { BLUE_RAMP, fmt, rampColor, shortDate } from "../lib/format";

/** Day x hour heatmap (sequential single-hue blue ramp) with hover read-out. */
export function Heatmap({ dates, values, min, max, unit = "kW", highlightHours }: {
  dates: string[]; values: number[][]; min: number; max: number; unit?: string; highlightHours?: [number, number];
}) {
  const [hover, setHover] = useState<{ d: number; h: number } | null>(null);
  return (
    <div>
      <div className="mb-2 h-5 text-xs text-slate-600" aria-live="polite">
        {hover ? `${shortDate(dates[hover.d])}, ${String(hover.h).padStart(2, "0")}:00 — ${fmt(values[hover.d][hover.h], 1)} ${unit}` : "Hover a cell to read the value"}
      </div>
      <div className="overflow-x-auto">
        <div className="grid min-w-[640px] gap-[2px]" style={{ gridTemplateColumns: `72px repeat(24, minmax(16px, 1fr))` }}>
          <div />
          {Array.from({ length: 24 }, (_, h) => (
            <div key={h} className={`text-center text-[10px] ${highlightHours && h >= highlightHours[0] && h < highlightHours[1] ? "font-semibold text-orange-700" : "text-slate-400"}`}>
              {h % 3 === 0 ? h : ""}
            </div>
          ))}
          {dates.map((d, i) => (
            <div key={d} className="contents">
              <div className="pr-2 text-right text-[10px] leading-4 text-slate-500">{shortDate(d)}</div>
              {values[i].map((v, h) => (
                <div
                  key={h}
                  onMouseEnter={() => setHover({ d: i, h })}
                  onMouseLeave={() => setHover(null)}
                  className="h-4 rounded-[2px]"
                  style={{ background: rampColor(v, min, max), outline: hover?.d === i && hover?.h === h ? "2px solid #0f2747" : undefined }}
                  title={`${d} ${h}:00 – ${fmt(v, 1)} ${unit}`}
                />
              ))}
            </div>
          ))}
        </div>
      </div>
      <div className="mt-3 flex items-center gap-2 text-[11px] text-slate-500">
        <span>{fmt(min, 0)} {unit}</span>
        <div className="flex">
          {BLUE_RAMP.map((c) => <span key={c} className="h-2.5 w-5" style={{ background: c }} />)}
        </div>
        <span>{fmt(max, 0)} {unit}</span>
      </div>
    </div>
  );
}
