import { useState } from "react";
import type { RunDetail } from "../lib/api";

/** Revenue, EBITDA and profit after tax by year. One-hue ordered ramp (validated: dataviz validate_palette --ordinal).
 *  The budget year is hatched because it is a forecast, not audited. */
export function PnlChart({ d }: { d: RunDetail }) {
  const [tip, setTip] = useState<{ x: number; y: number; text: string } | null>(null);
  const f = d.financials;
  if (!f) return null;
  const IS = Object.fromEntries(f.statements.income_statement.map((r) => [r.key, r.values]));
  const series = ([["revenue", "Revenue", "var(--c1)"], ["ebitda", "EBITDA", "var(--c2)"], ["pat", "Profit after tax", "var(--c3)"]] as const).filter(([k]) => IS[k]);
  const years = f.years, W = 720, H = 260, L = 52, B = 34, T = 16, R = 8;
  const max = Math.max(...series.flatMap(([k]) => IS[k].map((v) => v ?? 0)));
  const step = [1000, 2000, 2500, 5000, 10000].find((s) => max / s <= 5) ?? 5000;
  const top = Math.ceil(max / step) * step;
  const y = (v: number) => T + (H - T - B) * (1 - v / top);
  const gw = (W - L - R) / years.length, bw = Math.min(26, (gw - 18) / series.length);
  const x0 = (i: number) => L + gw * i + (gw - bw * series.length - 2 * (series.length - 1)) / 2;
  const lastAudited = years.map((yr) => /f$/i.test(yr)).lastIndexOf(false);

  return (
    <figure className="chart" onMouseLeave={() => setTip(null)}>
      <figcaption>
        <b>Revenue, EBITDA and profit after tax</b>
        <span className="quiet">USD millions. The 2025 budget is hatched: it is the company's forecast, not audited.</span>
        <span className="legend">{series.map(([, n, c]) => <span key={n}><i style={{ background: c }} />{n}</span>)}</span>
      </figcaption>
      <div className="chart-box">
        <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Revenue, EBITDA and profit after tax by year">
          <defs><pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6" stroke="#fff" strokeWidth="2.5" /></pattern></defs>
          {Array.from({ length: top / step + 1 }, (_, i) => i * step).map((v) => (
            <g key={v}><line x1={L} x2={W - R} y1={y(v)} y2={y(v)} className="grid" /><text x={L - 8} y={y(v) + 4} className="axis" textAnchor="end">{v / 1000}m</text></g>
          ))}
          {years.map((yr, i) => {
            const fc = /f$/i.test(yr);
            return (
              <g key={yr}>
                {series.map(([k, name, col], j) => {
                  const v = IS[k][i] ?? 0, x = x0(i) + j * (bw + 2), h = y(0) - y(v);
                  const text = `${fc ? yr.replace(/f$/i, "") + " budget" : yr}: ${name} $${(v / 1000).toFixed(1)}m`;
                  return (
                    <g key={k} onMouseMove={(e) => setTip({ x: e.nativeEvent.offsetX, y: e.nativeEvent.offsetY, text })}>
                      <rect x={x - 3} y={T} width={bw + 6} height={H - T - B} fill="transparent" />
                      <rect x={x} y={y(v)} width={bw} height={h} rx={3} style={{ fill: col }} className="bar" />
                      {fc && <rect x={x} y={y(v)} width={bw} height={h} rx={3} fill="url(#hatch)" pointerEvents="none" />}
                      {i === lastAudited && <text x={x + bw / 2} y={y(v) - 6} className="val" textAnchor="middle">{(v / 1000).toFixed(1)}</text>}
                    </g>
                  );
                })}
                <text x={L + gw * i + gw / 2} y={H - 12} className="axis" textAnchor="middle">{fc ? `${yr.replace(/f$/i, "")} budget` : yr}</text>
              </g>
            );
          })}
          <line x1={L} x2={W - R} y1={y(0)} y2={y(0)} className="base" />
        </svg>
        {tip && <div className="tip" style={{ left: tip.x + 12, top: tip.y - 34 }}>{tip.text}</div>}
      </div>
    </figure>
  );
}

const AREAS: [string, string][] = [["PL", "Profit and loss"], ["BS", "Balance sheet"], ["CF", "Cash flow"], ["CL", "Memo claims"], ["PB", "Plausibility"], ["CIT", "Citations"]];

/** Failed checks by area, stacked by severity. Status colours always carry a label (legend + counts in the bars). */
export function FindingsByArea({ d, onPick }: { d: RunDetail; onPick?: (area: string) => void }) {
  const fails = (d.checks?.results ?? []).filter((r) => r.status === "FAIL");
  if (!fails.length) return null;
  const rows = AREAS.map(([p, name]) => {
    const f = fails.filter((r) => r.id.startsWith(p + "-"));
    return { p, name, High: f.filter((r) => r.severity === "High").length, Medium: f.filter((r) => r.severity === "Medium").length, Low: f.filter((r) => r.severity === "Low").length, total: f.length };
  }).filter((r) => r.total);
  const max = Math.max(...rows.map((r) => r.total));
  return (
    <figure className="chart">
      <figcaption>
        <b>Where the problems are</b><span className="quiet">Failed checks by area. Select an area to filter the list.</span>
        <span className="legend"><span><i style={{ background: "var(--red)" }} />High</span><span><i style={{ background: "var(--amber)" }} />Medium</span><span><i style={{ background: "var(--graphite)" }} />Low</span></span>
      </figcaption>
      <div className="area-rows">
        {rows.map((r) => (
          <button key={r.p} className="area" onClick={() => onPick?.(r.p)}>
            <span className="area-name">{r.name}</span>
            <span className="area-bar" style={{ width: `${(r.total / max) * 100}%` }}>
              {(["High", "Medium", "Low"] as const).filter((s) => r[s]).map((s) => (
                <i key={s} className={`seg-${s}`} style={{ flex: r[s] }} title={`${r.name}: ${r[s]} ${s.toLowerCase()}`}>{r[s]}</i>
              ))}
            </span>
            <span className="area-n">{r.total}</span>
          </button>
        ))}
      </div>
    </figure>
  );
}
