import { useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, type RunSummary, type Status } from "../lib/api";
import { ago, isLive, pct, STAGE_TEXT, stageText, when } from "../lib/format";
import { Empty, ErrorState, Skeleton, StatusLabel, Tick, useDocumentTitle } from "../components/ui";

type SortKey = "started" | "company" | "score" | "high";
const FILTERS: [Status | "ALL", string][] = [["ALL", "All"], ["NEEDS_REVIEW", "Needs review"], ["READY", "Ready"], ["FAILED", "Stopped"], ["RUNNING", "Running"]];

export default function ScreeningsPage({ demo }: { demo: boolean }) {
  useDocumentTitle("Screenings");
  const nav = useNavigate();
  const q = useQuery({
    queryKey: ["runs"], queryFn: api.runs,
    refetchInterval: (query) => ((query.state.data ?? []).some((r) => isLive(r.status)) ? 4000 : 30_000),
  });
  const [filter, setFilter] = useState<Status | "ALL">("ALL");
  const [text, setText] = useState("");
  const [sort, setSort] = useState<{ key: SortKey; dir: 1 | -1 }>({ key: "started", dir: -1 });

  const rows = useMemo(() => {
    const val = (r: RunSummary): string | number => sort.key === "company" ? (r.company ?? "").toLowerCase() : sort.key === "score" ? r.score ?? -1
      : sort.key === "high" ? r.fail_by_severity?.High ?? -1 : r.started_utc ?? "";
    return (q.data ?? [])
      .filter((r) => filter === "ALL" || r.status === filter || (filter === "RUNNING" && r.status === "RESUMED"))
      .filter((r) => !text || `${r.company} ${r.run_id}`.toLowerCase().includes(text.toLowerCase()))
      .sort((a, b) => (val(a) > val(b) ? 1 : val(a) < val(b) ? -1 : 0) * sort.dir);
  }, [q.data, filter, text, sort]);

  const all = q.data ?? [];
  const review = all.filter((r) => r.status === "NEEDS_REVIEW").length;
  const stopped = all.filter((r) => r.status === "FAILED").length;
  const th = (key: SortKey, label: string, right = false) => (
    <th className={right ? "r" : ""} aria-sort={sort.key === key ? (sort.dir === 1 ? "ascending" : "descending") : "none"}>
      <button className="sort" onClick={() => setSort((s) => ({ key, dir: s.key === key ? (s.dir === 1 ? -1 : 1) : key === "company" ? 1 : -1 }))}>
        {label}{sort.key === key ? (sort.dir === 1 ? " ↑" : " ↓") : ""}
      </button>
    </th>
  );

  return (
    <>
      <div className="lede">
        <div>
          <h1>Screenings</h1>
          <p>{q.isLoading ? "Loading screenings." : all.length === 0 ? "Nothing screened yet."
            : `${all.length} on file. ${review ? `${review} need${review > 1 ? "" : "s"} an analyst's review before IC` : "None waiting for review"}${stopped ? `; ${stopped} stopped and can be resumed` : ""}.`}</p>
        </div>
        {!demo && <Link className="btn go" to="/new">Start a screening</Link>}
      </div>

      {q.isError ? <ErrorState error={q.error} retry={() => q.refetch()} /> : q.isLoading ? <Skeleton lines={5} height={44} /> : all.length === 0 ? (
        <Empty title="No screenings yet">{!demo && <p><Link to="/new">Upload a memo and financial statements</Link> to run the first one.</p>}</Empty>
      ) : (
        <>
          <div className="tools">
            <div className="seg" role="group" aria-label="Filter by status">
              {FILTERS.map(([k, label]) => {
                const n = k === "ALL" ? all.length : all.filter((r) => r.status === k || (k === "RUNNING" && r.status === "RESUMED")).length;
                return <button key={k} className={filter === k ? "on" : ""} onClick={() => setFilter(k)}>{label} ({n})</button>;
              })}
            </div>
            <input className="find" placeholder="Search company or run" value={text} onChange={(e) => setText(e.target.value)} aria-label="Search screenings" />
          </div>
          <div className="wrap">
            <table className="ledger">
              <thead><tr>{th("company", "Company")}{th("started", "Screened")}<th>Status</th>{th("score", "Draft score", true)}{th("high", "High findings", true)}<th>Checked against source</th></tr></thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.run_id} className="open" tabIndex={0} onClick={() => nav(`/runs/${r.run_id}`)} onKeyDown={(e) => e.key === "Enter" && nav(`/runs/${r.run_id}`)}>
                    <td><strong>{r.company ?? "Company not read yet"}</strong><span className="sub">Run {r.run_id}</span></td>
                    <td title={when(r.started_utc)}>{ago(r.started_utc)}</td>
                    <td><StatusLabel status={r.status} />
                      {r.status === "FAILED" && <span className="sub">at {stageText(r.failed_stage)}</span>}
                      {isLive(r.status) && <span className="sub">{STAGE_TEXT[r.stage ?? ""] ?? ""}</span>}</td>
                    <td className="r">{r.score == null ? "" : <strong>{pct(r.score)}</strong>}</td>
                    <td className="r">{r.fail_by_severity?.High ?? ""}</td>
                    <td>{r.quotes_verified && <><Tick />{r.quotes_verified} quotes, {r.numbers_verified} numbers</>}</td>
                  </tr>
                ))}
                {rows.length === 0 && <tr><td colSpan={6} className="none">No screenings match. <button className="linkish" onClick={() => { setFilter("ALL"); setText(""); }}>Clear filters</button></td></tr>}
              </tbody>
            </table>
          </div>
        </>
      )}
    </>
  );
}
