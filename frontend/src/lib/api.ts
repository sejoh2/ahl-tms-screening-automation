// Typed client for the engine's web API (engine/webapi.py).

export type Status = "READY" | "NEEDS_REVIEW" | "FAILED" | "RUNNING" | "RESUMED";
export type Severity = "High" | "Medium" | "Low";

export interface RunSummary {
  run_id: string;
  company: string | null;
  status: Status;
  stage: string | null;
  started_utc: string | null;
  finished_utc: string | null;
  score: number | null;
  band: string | null;
  score_down_one: number | null;
  fail_by_severity: Record<Severity, number> | null;
  quotes_verified: string | null;
  numbers_verified: string | null;
  models: string[];
  failed_stage: string | null;
  error: string | null;
  has_output: boolean;
}

export interface CheckResult {
  id: string;
  year: string;
  expected: number | null;
  actual: number | null;
  diff: number | null;
  status: "PASS" | "FAIL" | "SKIPPED" | "INFO";
  severity: Severity | null;
  message: string;
  sources: string[];
}

export interface Score {
  score: number | null;
  type: "Rule" | "Judgement";
  comment: string;
  capped_from?: number;
}

export interface Section { score: number; band: string; sections: { team: number; business: number; scale: number } }

export interface Fact {
  key: string;
  item: number | null;
  value_text: string | null;
  value_number: number | null;
  doc: "MEMO" | "FS";
  page: number | null;
  quote: string;
  check: string | null;
}

export interface StatementLine { key: string; label: string; values: (number | null)[]; page: number }

export interface RunDetail {
  summary: RunSummary;
  stages: string[];
  meta: {
    inputs?: { memo_pages: number; fs_pages: number; memo_sha256: string; fs_sha256: string; text_layer_ok: boolean };
    timings_ms?: Record<string, number>;
    llm_calls?: { call: string; model?: string; via?: string; tokens?: number }[];
    model_probe?: string[];
    stage_log?: { stage: string; at: string }[];
    resumed_utc?: string[];
    n8n_execution_id?: string | null;
    fallback_facts?: { model: string; errors?: string[] } | null;
    fallback_financials?: { model: string; errors?: string[] } | null;
    fallback_judgement?: { model: string; errors?: string[] } | null;
    metrics?: { quotes_verified?: string; numbers_verified?: string };
  };
  checks?: { results: CheckResult[]; summary: { pass: number; fail: number; info: number; skipped: number; fail_by_severity: Record<Severity, number> } };
  scores?: Record<string, Score>;
  header?: Record<string, { value: string | number | null; comment?: string }>;
  dd?: string[];
  sensitivity?: { as_populated: Section; judgement_down_one: Section; rule_rows_only: Section };
  populate_report?: { cells_written?: number; integrity?: { ok: boolean }; template_fixes?: [string, string, string][] };
  facts?: Fact[];
  not_found?: string[];
  financials?: { years: string[]; units: string | null; statements: Record<"income_statement" | "balance_sheet" | "cash_flow", StatementLine[]> };
  citations?: { quotes_total: number; quotes_verified: number; numbers_total: number; numbers_verified: number };
  rubric: Record<string, { item: string; question: string; guide: string }>;
}

export interface Health {
  engine: { ok: boolean; version: string };
  n8n: { ok: boolean; url: string; detail: string };
  template: { sha256: string; file: string };
  models: string[];
  runs: { total: number; failed: number; needs_review: number; ready: number; running: number };
  gemini?: { selected: string; probes: string[] };
}

export interface Me { auth: boolean; user: string | null; demo_mode: boolean; n8n_url?: string }

export class ApiError extends Error {
  constructor(message: string, public status: number) { super(message); }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, init);
  if (r.status === 401) {
    window.location.href = "/login";
    throw new ApiError("Sign-in required", 401);
  }
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new ApiError(body.detail || `The server answered ${r.status}.`, r.status);
  return body as T;
}

export const api = {
  me: () => request<Me>("/api/me"),
  runs: () => request<RunSummary[]>("/api/runs"),
  run: (id: string) => request<RunDetail>(`/api/runs/${encodeURIComponent(id)}`),
  health: (probe = false) => request<Health>(`/api/health${probe ? "?probe=1" : ""}`),
  resume: (id: string) => request<{ resuming: string }>(`/api/runs/${encodeURIComponent(id)}/resume`, { method: "POST" }),
  logout: () => fetch("/api/logout", { method: "POST" }),
};

/** Upload with real progress (fetch can't report upload progress). */
export function startScreening(memo: File, financials: File, onProgress: (fraction: number) => void): Promise<{ run_id: string }> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    const fd = new FormData();
    fd.append("memo", memo);
    fd.append("financials", financials);
    xhr.open("POST", "/api/screenings");
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(e.loaded / e.total);
    xhr.onload = () => {
      let body: { run_id?: string; detail?: string } = {};
      try { body = JSON.parse(xhr.responseText); } catch { /* keep empty */ }
      if (xhr.status >= 200 && xhr.status < 300 && body.run_id) resolve({ run_id: body.run_id });
      else reject(new ApiError(body.detail || `The server answered ${xhr.status}.`, xhr.status));
    };
    xhr.onerror = () => reject(new ApiError("The engine could not be reached. Is it running?", 0));
    xhr.send(fd);
  });
}

export const downloadUrl = (id: string) => `/runs/${encodeURIComponent(id)}/file`;
export const exceptionsUrl = (id: string) => `/runs/${encodeURIComponent(id)}/exceptions`;
/** Where the n8n editor is reachable; the engine reports it in /api/me (N8N_PUBLIC_URL). */
export let N8N_URL = "http://localhost:5678";
export function setN8nUrl(url?: string) { if (url) N8N_URL = url; }
export const WORKFLOW_ID = "ahlTmsScreening1";
