import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { ErrorState, Skeleton, Tick, useDocumentTitle } from "../components/ui";
import { Explain } from "../components/Help";

export default function SystemPage({ demo }: { demo: boolean }) {
  useDocumentTitle("System");
  const [probe, setProbe] = useState(false);
  const q = useQuery({ queryKey: ["health", probe], queryFn: () => api.health(probe), refetchInterval: probe ? false : 15_000 });
  const h = q.data;
  const row = (name: string, what: string, ok: boolean | null, detail: React.ReactNode) => (
    <tr><td><strong>{name}</strong><span className="sub">{what}</span></td>
      <td>{ok == null ? <span className="quiet">Not checked</span> : ok ? <><Tick />Working</> : <span className="miss">Not working</span>}</td><td>{detail}</td></tr>
  );
  return (
    <>
      <div className="lede">
        <div><h1>System</h1><p>The parts a screening depends on, and how many screenings are in each state.</p></div>
        {!demo && <button className="btn" disabled={q.isFetching && probe} onClick={() => { setProbe(true); q.refetch(); }}>{q.isFetching && probe ? "Checking Gemini" : "Check Gemini now"}</button>}
      </div>
      <Explain>Gemini is only checked when you press the button, because on the free tier each check uses one request from each model's daily allowance.</Explain>
      {q.isError ? <ErrorState error={q.error} retry={() => q.refetch()} /> : !h ? <Skeleton lines={4} height={40} /> : (
        <>
          <div className="wrap"><table className="ledger">
            <thead><tr><th>Part</th><th>State</th><th>Detail</th></tr></thead>
            <tbody>
              {row("Engine", "Checks, scoring, the template writer and this app", h.engine.ok, `Version ${h.engine.version}.`)}
              {!demo && row("n8n workflow", "Runs each screening step by step", h.n8n.ok, h.n8n.ok
                ? <a href={h.n8n.url} target="_blank" rel="noopener">Open n8n</a> : <>Not answering. On the hosted copy it may be waking up (about a minute; this check wakes it). Locally: <code>docker compose up -d</code>.</>)}
              {row("AHL template", "The TMS workbook that gets filled in", true, `${h.template.file}, fingerprint ${h.template.sha256}.`)}
              {row("Gemini", "Reads the documents and drafts judgement scores", h.gemini ? h.gemini.probes.some((p) => / ok /.test(p)) : null,
                h.gemini ? `Using ${h.gemini.selected}. ${h.gemini.probes.join("; ")}.` : `Tried in this order: ${h.models.join(", ")}.`)}
            </tbody>
          </table></div>
          <div className="counts">
            <div><b>{h.runs.total}</b>screenings on file</div>
            <div><b>{h.runs.needs_review}</b>waiting for review</div>
            <div><b>{h.runs.ready}</b>ready</div>
            <div><b>{h.runs.failed}</b>stopped, can be resumed</div>
            <div><b>{h.runs.running}</b>running now</div>
          </div>
        </>
      )}
    </>
  );
}
