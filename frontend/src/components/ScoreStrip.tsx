import type { RunDetail } from "../lib/api";
import { pct } from "../lib/format";

export const SECTIONS = [
  { key: "team", name: "Team", weight: "35% weight", rows: [23, 24, 25, 26, 27, 28, 29] },
  { key: "business", name: "Business model", weight: "50% weight", rows: [32, 33, 34, 35, 36, 37, 38] },
  { key: "scale", name: "Ability to scale", weight: "15% weight", rows: [41, 42, 43, 44] },
] as const;

/** AHL's risk matrix as a strip: one square per row, shaded by score; hatched when blank; outlined when lowered by a check. */
export default function ScoreStrip({ d, onPick }: { d: RunDetail; onPick?: (row: number) => void }) {
  const base = d.sensitivity!.as_populated;
  return (
    <div className="strip">
      {SECTIONS.map((sec) => (
        <div className="strip-group" key={sec.key}>
          <div className="name"><b>{sec.name}</b>{sec.weight}</div>
          <div className="cells">
            {sec.rows.map((r) => {
              const s = d.scores?.[String(r)];
              const rb = d.rubric[String(r)];
              const v = s?.score ?? null;
              const tag = s?.type === "Rule" ? "scored by rule" : s?.capped_from ? `lowered from ${s.capped_from}` : "draft for the analyst";
              return (
                <button key={r} type="button" onClick={() => onPick?.(r)}
                  className={`cell ${v == null ? "blank" : `v${v}`}${s?.capped_from ? " capped" : ""}`}
                  title={`Row ${r}, ${rb?.item}: ${v ?? "no information"} (${tag})`} aria-label={`Row ${r} ${rb?.item}: ${v ?? "blank"}`}>
                  {v ?? ""}
                </button>
              );
            })}
          </div>
          <div className="pct">{pct(base.sections[sec.key], 0)}</div>
        </div>
      ))}
      <div className="strip-key">
        <span><i className="k1" />1</span><span><i className="k2" />2</span><span><i className="k3" />3</span>
        <span><i className="kb" />no information</span><span><i className="kc" />lowered by a check</span>
      </div>
    </div>
  );
}
