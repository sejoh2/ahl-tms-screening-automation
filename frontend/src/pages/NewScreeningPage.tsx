import { useRef, useState, type DragEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { startScreening } from "../lib/api";
import { useToast } from "../components/Toast";
import { useDocumentTitle } from "../components/ui";

const MAX_MB = 20;

function FilePick({ label, file, onFile }: { label: string; file: File | null; onFile: (f: File | null, err?: string) => void }) {
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const take = (f?: File) => {
    if (!f) return;
    if (f.type !== "application/pdf" && !f.name.toLowerCase().endsWith(".pdf")) return onFile(null, `${f.name} is not a PDF. Export it as PDF and add it again.`);
    if (f.size > MAX_MB * 1024 * 1024) return onFile(null, `${f.name} is larger than ${MAX_MB} MB.`);
    onFile(f);
  };
  const drop = (e: DragEvent) => { e.preventDefault(); setOver(false); take(e.dataTransfer.files[0]); };
  return (
    <div className={`file${over ? " over" : ""}${file ? " ok" : ""}`} onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)} onDrop={drop}>
      <b>{label}</b>
      {file ? (
        <div className="chosen"><span>{file.name}</span><span className="quiet">{(file.size / 1024).toFixed(0)} KB</span>
          <button className="linkish" onClick={() => { onFile(null); if (input.current) input.current.value = ""; }}>Remove</button></div>
      ) : (
        <span className="hint">Drop the PDF here, or <button className="linkish" onClick={() => input.current?.click()}>choose a file</button>.</span>
      )}
      <input ref={input} type="file" accept="application/pdf,.pdf" hidden onChange={(e) => take(e.target.files?.[0])} />
    </div>
  );
}

export default function NewScreeningPage({ demo }: { demo: boolean }) {
  useDocumentTitle("Start a screening");
  const nav = useNavigate();
  const qc = useQueryClient();
  const toast = useToast();
  const [memo, setMemo] = useState<File | null>(null);
  const [fs, setFs] = useState<File | null>(null);
  const [error, setError] = useState("");
  const [progress, setProgress] = useState<number | null>(null);

  if (demo) return <p className="note warn">This copy is read-only. New screenings run on the full system.</p>;

  const busy = progress !== null;
  const submit = async () => {
    if (!memo || !fs) return;
    setError(""); setProgress(0);
    try {
      const { run_id } = await startScreening(memo, fs, setProgress);
      toast("ok", "Screening started. This page follows it as it runs.");
      qc.invalidateQueries({ queryKey: ["runs"] });
      nav(`/runs/${run_id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setProgress(null);
    }
  };

  return (
    <>
      <div className="lede"><div><h1>Start a screening</h1><p>Add the company's investment memo and its financial statements. Both must be PDFs with selectable text, up to {MAX_MB} MB each.</p></div></div>
      {error && <p className="note err">{error}</p>}
      <div className="pick">
        <FilePick label="Investment memo" file={memo} onFile={(f, e) => { setMemo(f); setError(e ?? ""); }} />
        <FilePick label="Financial statements and budget" file={fs} onFile={(f, e) => { setFs(f); setError(e ?? ""); }} />
      </div>
      <div className="actions" style={{ marginTop: 20 }}>
        <button className="btn go" disabled={!memo || !fs || busy} onClick={submit}>{busy ? "Starting screening" : "Start screening"}</button>
        {!busy && (!memo || !fs) && <span className="quiet">Add both files to start.</span>}
        {busy && (
          <div className="upload" role="progressbar" aria-valuenow={Math.round((progress ?? 0) * 100)} aria-valuemin={0} aria-valuemax={100}>
            <div className="upload-bar"><i style={{ width: `${(progress ?? 0) * 100}%` }} /></div>
            <span className="quiet">{(progress ?? 0) < 1 ? `Uploading ${Math.round((progress ?? 0) * 100)}%` : "Uploaded. Handing the files to the workflow."}</span>
          </div>
        )}
      </div>
      <section className="steps-text">
        <h2>What happens next</h2>
        <ol>
          <li>Gemini reads both documents and returns every figure with the page and the sentence it came from.</li>
          <li>The engine finds each sentence and number on that page, then runs 142 checks: do the statements add up, do the memo's claims match the audited accounts and AHL's country list.</li>
          <li>Rows with numeric thresholds are scored by code. The others are drafted by Gemini against AHL's guide and lowered where the documents lack the evidence.</li>
          <li>AHL's template is filled in, with a sheet listing every finding and its source. It usually takes two to four minutes.</li>
        </ol>
      </section>
    </>
  );
}
