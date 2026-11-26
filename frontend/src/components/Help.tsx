import { useId, useState, type ReactNode } from "react";

/** Plain-language definitions for every term the app uses. One source, so the same word always means the same thing. */
export const TERMS = {
  draftScore: "The deal's score on AHL's risk matrix, using the template's weights: team 35%, business model 50%, ability to scale 15%. It is a draft until an analyst confirms the judgement rows.",
  band: "AHL's bands from the template: under 50% do not proceed, 50 to 70% monitor passively, over 70% actively cultivate the relationship.",
  downside: "The same score if every judgement row were one point lower. A big drop means the result leans on judgement, not on audited numbers.",
  rule: "Scored by code from the audited accounts using AHL's own thresholds, for example revenue growth above 30% scores 3.",
  draft: "Suggested by Gemini against AHL's guide text, with page references. An analyst confirms or changes it.",
  lowered: "Gemini suggested a higher score, but the evidence AHL's guide asks for is not in the documents, so code lowered it.",
  blank: "The documents say nothing on this row, so it is left blank instead of guessed. Blank rows don't count in the section score.",
  high: "A problem that changes a score or a credit number, or a memo claim that is off by more than 10%. Clear these before IC.",
  medium: "A presentation or classification error that doesn't change a score. Raise it in due diligence.",
  low: "Worth knowing; ask about it when convenient.",
  info: "A value worth knowing with no pass or fail, for example cost of risk.",
  checked: "Every sentence Gemini quoted was searched for on the page it cited, and every number on the page it came from. A miss becomes a high finding.",
  fallback: "If Gemini fails three times, the engine tries the other models in turn so the run can finish.",
  review: "The run is held for an analyst while any high finding is open.",
} as const;

export function Help({ term, children }: { term?: keyof typeof TERMS; children?: ReactNode }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  const text = children ?? (term ? TERMS[term] : "");
  return (
    <span className="help" onMouseEnter={() => setOpen(true)} onMouseLeave={() => setOpen(false)}>
      <button type="button" className="help-btn" aria-describedby={open ? id : undefined} aria-label="What does this mean?"
        onFocus={() => setOpen(true)} onBlur={() => setOpen(false)} onClick={() => setOpen((o) => !o)}>?</button>
      {open && <span role="tooltip" id={id} className="help-pop">{text}</span>}
    </span>
  );
}

/** One line under a section title: what this is, and what to do with it. */
export const Explain = ({ children }: { children: ReactNode }) => <p className="explain">{children}</p>;
