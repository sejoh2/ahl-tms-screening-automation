import { useMemo, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, downloadUrl, exceptionsUrl, type CheckResult, type RunDetail } from "../lib/api";
import { acct, fieldName, isFinal, isLive, pct, STAGE_TEXT, stageText, when } from "../lib/format";
import { ConfirmDialog, Empty, ErrorState, Skeleton, StatusLabel, Tick, useDocumentTitle } from "../components/ui";
import { useToast } from "../components/Toast";
import ScoreStrip, { SECTIONS } from "../components/ScoreStrip";
import WorkflowMap from "../components/WorkflowMap";
import { FindingsByArea, PnlChart } from "../components/Charts";
import { Explain, Help } from "../components/Help";

const TABS = [
  ["findings", "Findings"], ["matrix", "Risk matrix"], ["fields", "Template fields"], ["dd", "Due diligence"],
  ["financials", "Financials"], ["sources", "Sources"], ["record", "Run record"],
] as const;
type Tab = (typeof TABS)[number][0];

export default function RunPage({ demo }: { demo: boolean }) {
  const { id = "" } = useParams();
  const [params, setParams] = useSearchParams();
  const tab = (params.get("tab") as Tab) || "findings";
  const setTab = (t: Tab, extra?: Record<string, string>) => setParams({ tab: t, ...extra }, { replace: true });
  const qc = useQueryClient();
  const toast = useToast();
  const [confirm, setConfirm] = useState(false);

  const q = useQuery({
    queryKey: ["run", id], queryFn: () => api.run(id),
    refetchInterval: (query) => (query.state.data && isLive(query.state.data.summary.status) ? 3000 : false),
  });
  const resume = useMutation({
    mutationFn: () => api.resume(id),
    onSuccess: () => { toast("ok", "Resuming from the last saved step."); qc.invalidateQueries({ queryKey: ["run", id] }); qc.invalidateQueries({ queryKey: ["runs"] }); },
    onError: (e) => toast("err", e instanceof Error ? e.message : String(e)),
  });
  useDocumentTitle(q.data?.summary.company ?? "Screening");

  if (q.isError) return <ErrorState error={q.error} retry={() => q.refetch()} />;
  if (q.isLoading || !q.data) return <><Skeleton lines={2} height={30} /><Skeleton lines={6} /></>;
  const d = q.data, s = d.summary;

  return (
    <>
      <Link className="back" to="/">All screenings</Link>
      <div className="lede">
        <div>
          <h1>{s.company ?? "Reading the documents"}</h1>
          <p>Started {when(s.started_utc)}{s.finished_utc ? `, finished ${when(s.finished_utc)}` : ""}. Run {s.run_id}.</p>
        </div>
        <div className="actions">
          <StatusLabel status={s.status} />
          {s.status === "NEEDS_REVIEW" && <Help term="review" />}
          {s.has_output && <a className="btn go" href={downloadUrl(s.run_id)}>Download workbook</a>}
          {s.has_output && <a className="btn" href={exceptionsUrl(s.run_id)}>Findings as CSV</a>}
          {s.status === "FAILED" && !demo && <button className="btn go" disabled={resume.isPending} onClick={() => setConfirm(true)}>{resume.isPending ? "Resuming" : "Resume run"}</button>}
        </div>
      </div>

      {s.status === "FAILED" && (
        <p className="note err"><strong>Stopped while {stageText(s.failed_stage).toLowerCase()}.</strong> {s.error}{" "}
          Resume continues from the last saved step, so the documents are not read again.</p>
      )}
      {isLive(s.status) && <p className="note ok">Running now. This page updates on its own; you can leave it and come back.</p>}

      {d.sensitivity && <Verdict d={d} onRow={() => setTab("matrix")} />}
      <WorkflowMap d={d} demo={demo} />

      {(d.checks || d.facts) && (
        <>
          <div className="switch" role="tablist">
            {TABS.filter(([k]) => available(k, d)).map(([k, label]) => (
              <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>
                {label}{k === "findings" && d.checks ? <span className="n">{d.checks.summary.fail}</span> : null}
              </button>
            ))}
          </div>
          <div role="tabpanel">
            {tab === "findings" && <Findings d={d} area={params.get("area")} setArea={(a) => setTab("findings", a ? { area: a } : {})} />}
            {tab === "matrix" && <Matrix d={d} />}
            {tab === "fields" && <Fields d={d} />}
            {tab === "dd" && <DueDiligence d={d} />}
            {tab === "financials" && <Financials d={d} />}
            {tab === "sources" && <Sources d={d} />}
            {tab === "record" && <Record d={d} />}
          </div>
        </>
      )}

      <ConfirmDialog open={confirm} onClose={() => setConfirm(false)} onConfirm={() => resume.mutate()} confirm="Resume run" title="Resume this run?"
        body={<p>It continues from the last step that finished ({STAGE_TEXT[s.stage ?? ""] ?? "the start"}). Steps that already ran are reused, so the documents are not sent to Gemini again unless reading them is what failed.</p>} />
    </>
  );
}

function available(k: Tab, d: RunDetail) {
  return k === "findings" ? !!d.checks : k === "matrix" ? !!d.scores : k === "fields" ? !!d.header : k === "dd" ? !!d.dd
    : k === "financials" ? !!d.financials : k === "sources" ? !!d.facts : true;
}

function Verdict({ d, onRow }: { d: RunDetail; onRow: () => void }) {
  const sens = d.sensitivity!, base = sens.as_populated, sev = d.checks?.summary.fail_by_severity;
  const scores = Object.values(d.scores ?? {});
  const blank = scores.filter((x) => x.score == null).length, lowered = scores.filter((x) => x.capped_from).length;
  return (
    <section className="panel">
      <div className="verdict">
        <div>
          <div className="eyebrowless">Draft score <Help term="draftScore" /></div>
          <div className="score">{pct(base.score)}<small>{base.band.toLowerCase()} <Help term="band" /></small></div>
          <p>It falls to <strong>{pct(sens.judgement_down_one.score)}</strong> if every judgement call is one point lower <Help term="downside" />, and the rows scored by rule alone give {pct(sens.rule_rows_only.score)}.{" "}
            {sev?.High ? <><strong>{sev.High} high findings</strong> need clearing before this goes to IC.</> : "No high findings are open."}{" "}
            {blank ? `${blank} row${blank > 1 ? "s are" : " is"} blank because the documents don't cover ${blank > 1 ? "them" : "it"}.` : ""}
            {lowered ? ` ${lowered} suggested score${lowered > 1 ? "s were" : " was"} lowered for lack of evidence.` : ""}</p>
        </div>
        <div>
          <div className="eyebrowless">AHL's risk matrix, one square per row <Help>Each square is one row of the TMS risk matrix. Darker green is a higher score. Hatched means blank (no information). An amber outline means code lowered Gemini's suggestion. Select a square to open the risk matrix.</Help></div>
          <ScoreStrip d={d} onPick={onRow} />
        </div>
      </div>
      <div className="tieout">
        <span><Tick /><strong>{d.meta.metrics?.quotes_verified}</strong> quotes and <strong>{d.meta.metrics?.numbers_verified}</strong> numbers found on the cited page <Help term="checked" /></span>
        {sev && <span><strong className="lvl High">{sev.High} high</strong>, <strong className="lvl Medium">{sev.Medium} medium</strong>, <strong>{sev.Low} low</strong> findings</span>}
      </div>
    </section>
  );
}

const AREA_NAME: Record<string, string> = { PL: "Profit and loss", BS: "Balance sheet", CF: "Cash flow", CL: "Memo claims", PB: "Plausibility", CIT: "Citations" };

function Findings({ d, area, setArea }: { d: RunDetail; area: string | null; setArea: (a: string | null) => void }) {
  const [level, setLevel] = useState<"High" | "Medium" | "Low" | "Info" | "All">("High");
  const [text, setText] = useState("");
  const rows = useMemo(() => {
    const order: Record<string, number> = { High: 0, Medium: 1, Low: 2, Info: 3 };
    return (d.checks?.results ?? []).filter((r) => r.status === "FAIL" || r.status === "INFO")
      .map((r) => ({ ...r, level: r.status === "INFO" ? "Info" : (r.severity as string) }))
      .sort((a, b) => order[a.level] - order[b.level] || a.id.localeCompare(b.id) || String(a.year).localeCompare(String(b.year)));
  }, [d]);
  const inArea = (r: CheckResult) => !area || r.id.startsWith(area + "-");
  const shown = rows.filter((r) => inArea(r) && (level === "All" || r.level === level) && (!text || `${r.message} ${r.id} ${r.year}`.toLowerCase().includes(text.toLowerCase())));
  const count = (l: string) => rows.filter((r) => inArea(r) && r.level === l).length;
  return (
    <>
      <Explain>Each finding is a check that failed against the source documents, with what to ask the company. Clear the high ones before IC; the others feed due diligence.</Explain>
      <FindingsByArea d={d} onPick={(a) => { setArea(a); setLevel("All"); }} />
      <div className="tools">
        <div className="seg" role="group" aria-label="Severity">
          {(["High", "Medium", "Low", "Info", "All"] as const).map((l) => (
            <button key={l} className={level === l ? "on" : ""} onClick={() => setLevel(l)}>{l === "Info" ? "For information" : l} ({l === "All" ? rows.filter(inArea).length : count(l)})</button>
          ))}
        </div>
        <Help term={level === "All" ? "high" : (level.toLowerCase() as "high" | "medium" | "low" | "info")} />
        {area && <span className="chip">{AREA_NAME[area] ?? area} <button aria-label="Clear area filter" onClick={() => setArea(null)}>×</button></span>}
        <input className="find" placeholder="Search findings" value={text} onChange={(e) => setText(e.target.value)} aria-label="Search findings" />
      </div>
      <div className="wrap">
        <table className="ledger">
          <thead><tr><th>Severity</th><th>Area</th><th>Year</th><th>Finding and what to ask</th><th>Source</th></tr></thead>
          <tbody>
            {shown.map((r, i) => (
              <tr key={r.id + r.year + i} className={`finding ${r.level}`}>
                <td><span className={`lvl ${r.level}`}>{r.level}</span><span className="sub">{r.id}</span></td>
                <td>{AREA_NAME[r.id.split("-")[0]] ?? r.id}</td><td>{r.year}</td><td>{r.message}</td><td>{r.sources.join(", ")}</td>
              </tr>
            ))}
            {shown.length === 0 && <tr><td colSpan={5} className="none">No findings match these filters.</td></tr>}
          </tbody>
        </table>
      </div>
      <p className="quiet small">{d.checks!.summary.pass} checks passed. The full list of checks and their thresholds is in the repository (financial-tieout skill).</p>
    </>
  );
}

function Matrix({ d }: { d: RunDetail }) {
  const kind = (r: number) => {
    const s = d.scores?.[String(r)];
    if (!s) return null;
    if (s.type === "Rule") return <span className="kind">Scored by rule <Help term="rule" /></span>;
    if (s.capped_from) return <span className="kind capped">Lowered from {s.capped_from} <Help term="lowered" /></span>;
    if (s.score == null) return <span className="kind">Blank <Help term="blank" /></span>;
    return <span className="kind">Draft for the analyst <Help term="draft" /></span>;
  };
  return (
    <>
      <Explain>AHL's TMS risk matrix as filled in the workbook. Rows scored by rule come from the audited numbers. Draft rows are Gemini's suggestions for you to confirm or change. Each comment says what the score rests on and what would change it.</Explain>
      {SECTIONS.map((sec) => (
        <section key={sec.key} className="block">
          <h2>{sec.name} <span className="quiet">{sec.weight}, section score {pct(d.sensitivity?.as_populated.sections[sec.key], 0)}</span></h2>
          <div className="wrap">
            <table className="ledger">
              <thead><tr><th>Row</th><th>Question</th><th className="r">Score</th><th>Basis and evidence</th></tr></thead>
              <tbody>
                {sec.rows.map((r) => {
                  const s = d.scores?.[String(r)], rb = d.rubric[String(r)];
                  return (
                    <tr key={r}>
                      <td>{r}</td>
                      <td><strong>{rb?.item}</strong><span className="sub">{rb?.question}</span></td>
                      <td className="r"><strong className="big">{s?.score ?? "blank"}</strong>{kind(r)}</td>
                      <td>{s?.comment}<details><summary>AHL's guide for this row</summary><div>{rb?.guide}</div></details></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      ))}
    </>
  );
}

const FIELD_NAME: Record<string, string> = {
  B2: "Deal leads (management call)", B3: "Business description", B4: "Competition with portfolio", B5: "Company name", B6: "Sector",
  B7: "Broad product alignment", B8: "Funding requested (USD)", B9: "Impact theory of change", B10: "Climate", B11: "2X alignment",
  B12: "Project country", B13: "Local founder", B15: "Workable security structuring", C15: "Security and structuring",
};
function Fields({ d }: { d: RunDetail }) {
  return (
    <>
      <Explain>The header fields at the top of the TMS Assessment sheet, with the cell each value was written to and why.</Explain>
      <div className="wrap"><table className="ledger"><thead><tr><th>Cell</th><th>Field</th><th>Entered</th><th>Why</th></tr></thead><tbody>
        {Object.entries(d.header ?? {}).map(([k, h]) => (
          <tr key={k}><td>{k}</td><td>{FIELD_NAME[k] ?? k}</td><td><strong>{typeof h.value === "number" ? h.value.toLocaleString("en-US") : h.value}</strong></td><td>{h.comment}</td></tr>
        ))}
      </tbody></table></div>
    </>
  );
}

function DueDiligence({ d }: { d: RunDetail }) {
  return (
    <section className="panel">
      <Explain>Questions for the management call and due diligence, written into the TMS Assessment sheet from row 49. Each comes from a failed check or a row the documents don't cover.</Explain>
      <ol className="dd">{(d.dd ?? []).map((x, i) => <li key={i}>{x}</li>)}</ol>
    </section>
  );
}

function Financials({ d }: { d: RunDetail }) {
  const [st, setSt] = useState<"income_statement" | "balance_sheet" | "cash_flow">("income_statement");
  const f = d.financials!;
  const names = { income_statement: "Income statement", balance_sheet: "Balance sheet", cash_flow: "Cash flow" };
  return (
    <>
      <Explain>The statements as Gemini read them from the PDF. Every number here was found on the page shown. The template uses 2022 to the 2025 budget; 2021 is kept for growth rates.</Explain>
      <PnlChart d={d} />
      <div className="tools">
        <div className="seg">{(Object.keys(names) as (keyof typeof names)[]).map((k) => <button key={k} className={st === k ? "on" : ""} onClick={() => setSt(k)}>{names[k]}</button>)}</div>
        <span className="quiet">USD thousands. Brackets are negative.</span>
      </div>
      <div className="wrap"><table className="ledger"><thead><tr><th>Line</th>{f.years.map((y) => <th key={y} className="r">{/f$/i.test(y) ? `${y.replace(/f$/i, "")} budget` : y}</th>)}<th className="r">Page</th></tr></thead><tbody>
        {f.statements[st].map((r) => (
          <tr key={r.key} className={/^(total|gross profit|ebitda|operating profit|profit|net cash|net increase|cash at end)/i.test(r.label) ? "total" : ""}>
            <td>{r.label}</td>{r.values.map((v, i) => <td key={i} className="r">{acct(v)}</td>)}<td className="r quiet">{r.page}</td>
          </tr>
        ))}
      </tbody></table></div>
    </>
  );
}

function Sources({ d }: { d: RunDetail }) {
  const [text, setText] = useState("");
  const facts = (d.facts ?? []).filter((f) => !text || `${f.key} ${f.value_text ?? ""} ${f.quote}`.toLowerCase().includes(text.toLowerCase()));
  return (
    <>
      <Explain>Every fact Gemini took from the documents, with the page and the exact sentence. A tick means the sentence was found on that page by the engine, not just claimed by the model.</Explain>
      <div className="tools">
        <input className="find" placeholder="Search facts and sentences" value={text} onChange={(e) => setText(e.target.value)} aria-label="Search facts" />
        {d.citations && <span><Tick />{d.citations.quotes_verified} of {d.citations.quotes_total} sentences found on the cited page</span>}
      </div>
      <div className="wrap"><table className="ledger"><thead><tr><th>Field</th><th>Value</th><th>Where</th><th>Sentence in the document</th><th>Found</th></tr></thead><tbody>
        {facts.map((f, i) => (
          <tr key={f.key + (f.item ?? "") + i}>
            <td>{fieldName(f.key)}{f.item != null ? ` (${f.item + 1})` : ""}</td>
            <td>{f.value_text ?? (f.value_number != null ? f.value_number.toLocaleString("en-US") : "")}</td>
            <td>{f.doc === "FS" ? "Financials" : "Memo"}, p.{f.page}</td>
            <td className="quote">{f.quote}</td>
            <td>{f.check === "PASS" ? <Tick title="Found on the cited page" /> : <span className="miss">{(f.check ?? "not checked").toLowerCase().replace("_", " ")}</span>}</td>
          </tr>
        ))}
        {facts.length === 0 && <tr><td colSpan={5} className="none">No facts match.</td></tr>}
      </tbody></table></div>
      {!!d.not_found?.length && <p className="quiet small">Not stated in the documents, so left blank: {d.not_found.map(fieldName).join("; ")}.</p>}
    </>
  );
}

function Record({ d }: { d: RunDetail }) {
  const m = d.meta, rep = d.populate_report;
  if (!m.stage_log) return <Empty title="Nothing recorded yet" />;
  return (
    <>
      <Explain>The audit trail for this run: when each step happened, which Gemini model answered, the document fingerprints, and every change made to AHL's template.</Explain>
      <div className="cols">
        <section className="panel"><h2>Steps</h2><table className="ledger"><tbody>
          {m.stage_log.map((x, i) => <tr key={i}><td>{STAGE_TEXT[x.stage] ?? x.stage}</td><td className="r">{when(x.at)}</td></tr>)}
          {(m.resumed_utc ?? []).map((t) => <tr key={t}><td>Resumed</td><td className="r">{when(t)}</td></tr>)}
        </tbody></table></section>
        <section className="panel"><h2>Gemini calls <Help term="fallback" /></h2><table className="ledger"><thead><tr><th>Call</th><th>Model</th><th className="r">Tokens</th></tr></thead><tbody>
          {(m.llm_calls ?? []).map((c, i) => <tr key={i}><td>{c.call.replace(/_/g, " ")}</td><td>{c.model}{c.via && <span className="sub">{c.via}</span>}</td><td className="r">{c.tokens ?? ""}</td></tr>)}
        </tbody></table></section>
        <section className="panel"><h2>Documents</h2><dl className="facts">
          <dt>Memo</dt><dd>{m.inputs?.memo_pages} pages, fingerprint {m.inputs?.memo_sha256.slice(0, 12)}</dd>
          <dt>Financials</dt><dd>{m.inputs?.fs_pages} pages, fingerprint {m.inputs?.fs_sha256.slice(0, 12)}</dd>
          <dt>Text layer</dt><dd>{m.inputs?.text_layer_ok ? "Present on every page" : "Missing on some pages; the PDF may be scanned"}</dd>
        </dl></section>
        <section className="panel"><h2>Template</h2><dl className="facts">
          <dt>Integrity</dt><dd>{rep?.integrity ? (rep.integrity.ok ? <><Tick />Image, comments and dropdowns unchanged</> : <span className="miss">Check failed</span>) : "Not written yet"}</dd>
          <dt>Cells written</dt><dd>{rep?.cells_written ?? ""}</dd></dl>
          {!!rep?.template_fixes?.length && <><h3>Changes made to the template</h3><ul className="plain">{rep.template_fixes.map((f, i) => <li key={i}>{f[0]}, {f[1]}: {f[2]}</li>)}</ul></>}
        </section>
      </div>
      {isFinal(d.summary.status) || <p className="quiet small">The record fills in as the run progresses.</p>}
    </>
  );
}
