import type { Status } from "./api";

export const pct = (x: number | null | undefined, d = 1) => (x == null ? "n/a" : `${(x * 100).toFixed(d)}%`);

/** Accounting format: thousands separators, negatives in brackets. */
export const acct = (x: number | null | undefined) =>
  x == null ? "" : x < 0 ? `(${Math.abs(x).toLocaleString("en-US")})` : x.toLocaleString("en-US");

export const when = (iso?: string | null) =>
  iso ? new Date(iso).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }) : "";

export const ago = (iso?: string | null) => {
  if (!iso) return "";
  const s = (Date.now() - new Date(iso).getTime()) / 1000;
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.round(s / 60)} min ago`;
  if (s < 86400) return `${Math.round(s / 3600)} h ago`;
  return when(iso);
};

export const STATUS_TEXT: Record<Status, string> = {
  READY: "Ready", NEEDS_REVIEW: "Needs review", FAILED: "Stopped", RUNNING: "Running", RESUMED: "Resuming",
};

export const STAGE_TEXT: Record<string, string> = {
  uploaded: "Uploaded", extracting: "Reading the documents", verifying: "Checking against source",
  drafting_scores: "Drafting scores", writing: "Filling the template", done: "Done",
  extract: "Reading the documents", verify: "Checking against source", judge: "Drafting scores", populate: "Filling the template",
};

export const isLive = (s: Status) => s === "RUNNING" || s === "RESUMED";
export const isFinal = (s: Status) => s === "READY" || s === "NEEDS_REVIEW";

export const fieldName = (key: string) => key.replace(/\./g, " / ").replace(/_/g, " ");

/** Plain words for a stage or a failed step, including n8n node names such as "Engine fallback: facts". */
export function stageText(stage?: string | null): string {
  const s = String(stage ?? "").toLowerCase();
  if (!s) return "unknown step";
  if (STAGE_TEXT[s]) return STAGE_TEXT[s];
  if (/fact|financ|extract|gemini_facts|gemini_financials/.test(s)) return "Reading the documents";
  if (/judg|draft|score/.test(s)) return "Drafting scores";
  if (/verif|check/.test(s)) return "Checking against source";
  if (/popul|templ|fill|writ/.test(s)) return "Filling the template";
  if (/start|creat|run/.test(s)) return "Starting the run";
  return stage ?? "unknown step";
}
