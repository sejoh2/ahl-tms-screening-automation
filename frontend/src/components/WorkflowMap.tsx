import { useState } from "react";
import { N8N_URL, WORKFLOW_ID, type RunDetail } from "../lib/api";
import { isFinal, when } from "../lib/format";

type State = "done" | "work" | "wait" | "fail" | "skip";
interface Node { id: string; x: number; y: number; w: number; h?: number; fb?: boolean; label: [string, string]; what: string }

// Mirrors the n8n workflow "AHL TMS screening" (viewBox 1240 x 300).
const NODES: Node[] = [
  { id: "files", x: 10, y: 122, w: 132, label: ["Files", "received"], what: "The web app sends the memo and the financial statements to the n8n workflow." },
  { id: "run", x: 172, y: 122, w: 132, label: ["Run", "created"], what: "The engine fingerprints both PDFs, reads the text of every page and prepares the two Gemini requests." },
  { id: "facts", x: 340, y: 30, w: 150, label: ["Gemini reads", "facts and claims"], what: "Every fact comes back with its page number and the sentence it came from." },
  { id: "tables", x: 340, y: 214, w: 150, label: ["Gemini reads", "financial tables"], what: "Every row of the P&L, balance sheet and cash flow, in printed order, with its page." },
  { id: "fbFacts", x: 520, y: 30, w: 118, h: 44, fb: true, label: ["Fallback:", "other models"], what: "Used if Gemini fails three times: the engine tries the other models in turn." },
  { id: "fbTables", x: 520, y: 226, w: 118, h: 44, fb: true, label: ["Fallback:", "other models"], what: "Used if Gemini fails three times: the engine tries the other models in turn." },
  { id: "check", x: 668, y: 122, w: 150, label: ["Checked", "against source"], what: "Each sentence and number is found on its cited page, then 142 checks run: arithmetic, memo claims against the audited accounts and AHL's lists, plausibility." },
  { id: "draft", x: 848, y: 122, w: 132, label: ["Scores", "drafted"], what: "Code scores the rows with numeric thresholds. Gemini drafts the rest against AHL's guide, and code lowers any score the documents can't support." },
  { id: "fbDraft", x: 848, y: 238, w: 132, h: 44, fb: true, label: ["Fallback:", "other models"], what: "Used if Gemini fails three times: the engine tries the other models in turn." },
  { id: "fill", x: 1010, y: 122, w: 110, label: ["Template", "filled"], what: "AHL's workbook is filled in without touching its formulas, comments or dropdowns, plus a sheet of findings with sources." },
  { id: "gate", x: 1140, y: 122, w: 92, label: ["Review", "gate"], what: "Any high finding sends the run to an analyst before it goes to IC." },
];
const EDGES: [string, string, boolean?][] = [
  ["files", "run"], ["run", "facts"], ["run", "tables"], ["facts", "check"], ["tables", "check"], ["check", "draft"], ["draft", "fill"], ["fill", "gate"],
  ["facts", "fbFacts", true], ["fbFacts", "check", true], ["tables", "fbTables", true], ["fbTables", "check", true], ["draft", "fbDraft", true], ["fbDraft", "fill", true],
];
const STATE_TEXT: Record<State, string> = { done: "Done", work: "Working", wait: "Waiting", fail: "Stopped here", skip: "Not needed" };

function states(d: RunDetail) {
  const s = d.summary, m = d.meta;
  const log = m.stage_log ?? [];
  const reached = new Set(log.map((x) => x.stage));
  const at = (st: string) => log.find((x) => x.stage === st)?.at;
  const final = isFinal(s.status);
  const st: Record<string, { state: State; time?: string | null }> = {};
  st.files = { state: "done", time: at("uploaded") };
  st.run = { state: "done", time: at("extracting") ?? at("uploaded") };
  const extracted = reached.has("verifying") || final;
  st.facts = { state: extracted ? "done" : "work", time: at("verifying") };
  st.tables = { state: extracted ? "done" : "work", time: at("verifying") };
  st.check = { state: reached.has("drafting_scores") || final ? "done" : reached.has("verifying") ? "work" : "wait", time: at("drafting_scores") };
  st.draft = { state: reached.has("writing") || final ? "done" : reached.has("drafting_scores") ? "work" : "wait", time: at("writing") };
  st.fill = { state: final ? "done" : reached.has("writing") ? "work" : "wait", time: s.finished_utc };
  st.gate = { state: final ? "done" : "wait", time: s.finished_utc };
  st.fbFacts = { state: m.fallback_facts ? "done" : "skip" };
  st.fbTables = { state: m.fallback_financials ? "done" : "skip" };
  st.fbDraft = { state: m.fallback_judgement ? "done" : "skip" };
  if (s.status === "FAILED") {
    const f = String(s.failed_stage ?? "").toLowerCase();
    const hit = /fact/.test(f) ? ["facts"] : /financ|table/.test(f) ? ["tables"] : /extract/.test(f) ? ["facts", "tables"]
      : /judg|draft|score/.test(f) ? ["draft"] : /verif|check/.test(f) ? ["check"] : /popul|templ|fill|writ/.test(f) ? ["fill"] : /start|creat/.test(f) ? ["run"] : [];
    hit.forEach((id) => (st[id].state = "fail"));
    Object.values(st).forEach((x) => { if (x.state === "work") x.state = hit.length ? "wait" : "fail"; });
  }
  return st;
}

function output(id: string, d: RunDetail): string {
  const m = d.meta, calls = m.llm_calls ?? [], c = d.citations, k = d.checks?.summary, rep = d.populate_report;
  const model = (call: string) => calls.find((x) => x.call === call)?.model;
  const scores = Object.values(d.scores ?? {});
  switch (id) {
    case "files": return m.inputs ? `Memo ${m.inputs.memo_pages} pages, financial statements ${m.inputs.fs_pages} pages.` : "";
    case "facts": return d.facts ? `${d.facts.length} facts${model("extract_facts") ? ` from ${model("extract_facts")}` : ""}.` : "";
    case "tables": return d.financials ? `${Object.values(d.financials.statements).reduce((a, r) => a + r.length, 0)} statement lines over ${d.financials.years.length} years${model("extract_financials") ? ` from ${model("extract_financials")}` : ""}.` : "";
    case "fbFacts": return m.fallback_facts ? `Answered by ${m.fallback_facts.model}.` : "";
    case "fbTables": return m.fallback_financials ? `Answered by ${m.fallback_financials.model}.` : "";
    case "fbDraft": return m.fallback_judgement ? `Answered by ${m.fallback_judgement.model}.` : "";
    case "check": return c && k ? `${c.quotes_verified} of ${c.quotes_total} sentences and ${c.numbers_verified} of ${c.numbers_total} numbers found on their pages. ${k.pass} checks passed, ${k.fail} failed.` : "";
    case "draft": return scores.length ? `${scores.filter((x) => x.type === "Rule").length} rows by rule, ${scores.filter((x) => x.type !== "Rule").length} drafted${model("judgement") ? ` by ${model("judgement")}` : ""}; ${scores.filter((x) => x.capped_from).length} lowered, ${scores.filter((x) => x.score == null).length} blank.` : "";
    case "fill": return rep?.cells_written ? `${rep.cells_written} cells written.${rep.integrity?.ok ? " Template parts unchanged." : ""}` : "";
    case "gate": return k ? (d.summary.status === "READY" ? "No high findings, so it is ready." : `${k.fail_by_severity.High} high findings, so it goes to an analyst.`) : "";
    default: return "";
  }
}

export default function WorkflowMap({ d, demo = false }: { d: RunDetail; demo?: boolean }) {
  const st = states(d);
  const [sel, setSel] = useState<string>(() => Object.entries(st).find(([, v]) => v.state === "work" || v.state === "fail")?.[0] ?? "gate");
  const [hover, setHover] = useState<string | null>(null);
  const shown = hover ?? sel;   // hover previews a step; click (or Enter) pins it
  const byId = Object.fromEntries(NODES.map((n) => [n.id, n]));
  const H = (n: Node) => n.h ?? 56;
  const exec = d.meta.n8n_execution_id;
  const node = byId[shown];
  const out = output(shown, d);

  return (
    <section className="panel wf">
      <header className="panel-head">
        <h2>How this run moved through the workflow</h2>
        <div className="actions">
          {demo ? <span className="quiet">n8n runs on the full system, not in this read-only copy</span> : <>
          <a href={`${N8N_URL}/workflow/${WORKFLOW_ID}`} target="_blank" rel="noopener">Open the workflow in n8n</a>
          {exec && <a href={`${N8N_URL}/workflow/${WORKFLOW_ID}/executions/${exec}`} target="_blank" rel="noopener">Open this run in n8n</a>}</>}
        </div>
      </header>
      <div className="wf-canvas">
        <svg viewBox="0 0 1240 300" role="img" aria-label="Workflow map. Select a step to see what it did.">
          {EDGES.map(([a, b, dashed]) => {
            const A = byId[a], B = byId[b];
            const [x1, y1, x2, y2] = [A.x + A.w, A.y + H(A) / 2, B.x, B.y + H(B) / 2];
            const p = dashed && A.x === B.x ? `M${A.x + A.w / 2},${A.y + H(A)} L${B.x + B.w / 2},${B.y}` : `M${x1},${y1} C${(x1 + x2) / 2},${y1} ${(x1 + x2) / 2},${y2} ${x2},${y2}`;
            const lit = st[a].state === "done" && (st[b].state === "done" || st[b].state === "work");
            return <path key={a + b} d={p} className={`wf-edge${dashed ? " fb" : ""}${lit ? " lit" : ""}`} />;
          })}
          {NODES.map((n) => (
            <g key={n.id} className={`wf-node ${st[n.id].state}${n.fb ? " fb" : ""}${shown === n.id ? " sel" : ""}`} tabIndex={0} role="button"
              aria-label={`${n.label.join(" ")}: ${STATE_TEXT[st[n.id].state]}`} onClick={() => setSel(n.id)}
              onMouseEnter={() => setHover(n.id)} onMouseLeave={() => setHover(null)} onFocus={() => setHover(n.id)} onBlur={() => setHover(null)}
              onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && setSel(n.id)}>
              <rect x={n.x} y={n.y} width={n.w} height={H(n)} rx={6} />
              <text x={n.x + 12} y={n.y + (n.fb ? 18 : 23)}>{n.label[0]}</text>
              <text x={n.x + 12} y={n.y + (n.fb ? 34 : 41)} className="b">{n.label[1]}</text>
              {!n.fb && <circle cx={n.x + n.w - 13} cy={n.y + 14} r={5} className="pip" />}
            </g>
          ))}
        </svg>
      </div>
      <div className="wf-detail" aria-live="polite">
        <div><span className={`wf-state ${st[shown].state}`}>{STATE_TEXT[st[shown].state]}</span>{st[shown].time && <span className="quiet"> {when(st[shown].time)}</span>}</div>
        <h3>{node.label.join(" ")}</h3>
        <p>{node.what}</p>
        {out && <p className="wf-out">{out}</p>}
        <p className="quiet small">Hover over any step to see what it does; click to keep it here.</p>
      </div>
    </section>
  );
}
