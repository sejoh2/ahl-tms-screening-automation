// Builds docs/Handover_Note.docx (max 2 pages). Requires the npm package docx@9.5.1:
//   npm i docx@9.5.1 && node docs/build/handover.js
// Figures come from docs/build/handover_facts.json, written by the engine run used for the deliverables.
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, WidthType, ShadingType,
  AlignmentType, LevelFormat, BorderStyle, HeadingLevel, ExternalHyperlink,
} = require("docx");

const F = JSON.parse(fs.readFileSync(path.join(__dirname, "handover_facts.json"), "utf8"));
const FONT = "Calibri";
const PAGE_W = 11906, MARGIN = 1080;              // A4, 0.75 in margins
const CONTENT_W = PAGE_W - 2 * MARGIN;            // 9746 DXA
const ACCENT = "1F3864";

const run = (text, o = {}) => new TextRun({ text, font: FONT, size: o.size || 22, bold: o.bold, italics: o.italics, color: o.color });
const p = (children, o = {}) => new Paragraph({ children: Array.isArray(children) ? children : [run(children)], spacing: { after: o.after ?? 60, before: o.before ?? 0 }, alignment: o.align });
const rich = (parts, o = {}) => p(parts.map(x => typeof x === "string" ? run(x) : run(x[0], x[1])), o);
const bullet = (parts) => new Paragraph({ numbering: { reference: "bul", level: 0 }, spacing: { after: 30 },
  children: (Array.isArray(parts) ? parts : [parts]).map(x => typeof x === "string" ? run(x) : run(x[0], x[1])) });
const num = (parts) => new Paragraph({ numbering: { reference: "num", level: 0 }, spacing: { after: 30 },
  children: (Array.isArray(parts) ? parts : [parts]).map(x => typeof x === "string" ? run(x) : run(x[0], x[1])) });
const h = (text) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun({ text, font: FONT })] });

const border = { style: BorderStyle.SINGLE, size: 4, color: "BFBFBF" };
const borders = { top: border, bottom: border, left: border, right: border };
function table(widths, rows, header = true) {
  return new Table({
    width: { size: CONTENT_W, type: WidthType.DXA }, columnWidths: widths,
    rows: rows.map((r, i) => new TableRow({
      tableHeader: header && i === 0,
      children: r.map((c, j) => new TableCell({
        borders, width: { size: widths[j], type: WidthType.DXA },
        margins: { top: 40, bottom: 40, left: 90, right: 90 },
        shading: header && i === 0 ? { fill: "D9E1F2", type: ShadingType.CLEAR, color: "auto" } : undefined,
        children: [new Paragraph({ spacing: { after: 0 }, children: [run(String(c), { size: 19, bold: header && i === 0 })] })],
      })),
    })),
  });
}

const children = [
  new Paragraph({ spacing: { after: 40 }, children: [new TextRun({ text: "Handover note: automated TMS screening", font: FONT, size: 32, bold: true, color: ACCENT })] }),
  new Paragraph({ spacing: { after: 120 }, border: { bottom: { style: BorderStyle.SINGLE, size: 6, color: ACCENT, space: 4 } },
    children: [run("Joseph Kyalo  |  AHL Data & Automation Analyst case study  |  26 November 2026  |  Repository: ", { size: 18, color: "595959" }),
      new ExternalHyperlink({ link: F.repo_url, children: [new TextRun({ text: "github.com/sejoh2/ahl-tms-screening-automation", font: FONT, size: 18, style: "Hyperlink" })] }),
      run(" (private; access on request)", { size: 18, color: "595959" })] }),

  h("1. Purpose"),
  p("Fill AHL's TMS screening template from an investment memo and financial statements, and show the analyst which figures can be trusted and which need follow-up. The output is a draft for the deal team: every value links to its source page, and nothing reaches the IC without an analyst's sign-off."),

  h("2. What was built and the tools used"),
  table([2000, 2300, 5446], [
    ["Component", "Tool", "Role"],
    ["Workflow", "n8n 2.46.6 (self-hosted, Docker)", "Upload form, Gemini calls with retries, fallback branch, review gate, returns the workbook; error workflow logs failures"],
    ["Extraction", "Gemini API (gemini-3.8-flash; 3 fallbacks)", "Reads both PDFs; returns each fact with page and verbatim quote; returns every statement row"],
    ["Verification engine", "Python 3.12, FastAPI (Docker)", "Checks quotes and numbers against the PDF text, runs " + F.checks_total + " tie-out and claim checks, scores rule-based rows, writes the template"],
    ["Skills", "5 Markdown skills in the repo", "Single source for the procedure, prompts, check catalogue, AHL rubric and writing rules"],
    ["Quality", "pytest, LibreOffice", F.tests + " tests on recorded model output; recalculation proves the template formulas resolve"],
  ]),

  h("3. How the automation works"),
  num([["Upload. ", { bold: true }], "The analyst opens the n8n form and uploads the memo and the financial statements."]),
  num([["Extract. ", { bold: true }], "Two Gemini calls run in parallel: facts and claims, and the financial tables. A call that fails after three retries goes to the engine, which tries each fallback model."]),
  num([["Verify. ", { bold: true }], "Code confirms every quote is on its cited page and every number is printed there, then runs the checks: statement arithmetic, memo claims against audited figures and AHL's own reference sheets, and plausibility tests."]),
  num([["Score. ", { bold: true }], "Code scores the six rows AHL defines with numbers (growth, PBT, capital efficiency, NIM, leverage, team tenure). Gemini drafts the judgement rows against AHL's guide text, citing pages; these are marked DRAFT."]),
  num([["Write. ", { bold: true }], "The engine fills AHL's template by editing its XML, so the image, comments and dropdowns stay intact, and adds an Exceptions & Sources sheet and a Source Extract sheet."]),
  num([["Gate. ", { bold: true }], "Any High exception sets the status to NEEDS_REVIEW. The form returns the workbook either way."]),

  h("4. Results on AgriWave"),
  table([3600, 6146], [
    ["Measure", "Result"],
    ["Citations", F.quotes + " quotes and " + F.numbers + " numbers verified on the cited page"],
    ["Checks", F.checks_line],
    ["Repeatability", F.repeat],
    ["Draft score", F.score_line],
    ["Funding requested (B8)", "$6.0m senior secured debt. The memo says $10m senior debt (p.1) and $6m debt plus $4m equity (p.3)"],
    ["Run time", F.runtime],
  ]),
  p([run("Findings for the deal team (detail and next steps on the Exceptions sheet):", { bold: true })], { before: 80, after: 30 }),
  bullet("Capital efficiency is 21.8% on audited 2024 figures, not the 32% the memo claims. This moves the score from 3 to 2."),
  bullet("Interest and fees at 65% of revenue imply a 271% yield on the 2024 loan book. Most revenue is likely input sales, so NIM can't be verified; that row is left blank."),
  bullet("Reported EBITDA leaves out other operating income in 2023 to 2025; the cash-flow statement does not reconcile to cash in any year; the 2025 budget has a subtotal error, a $600k retained-earnings gap and only $1.0m of new debt against a $6m request."),
  bullet("The memo calls Ghana Tier 2; AHL's Country Gating Screen lists it as Tier 1. 2X alignment rests on 60% women clients (Criterion 5); manager gender is not stated, so leadership is not assessed."),

  h("5. Controls and monitoring"),
  bullet("Every run writes inputs, model output, check results, every cell changed and its reason to output/runs/<run_id>, and one line of metrics to logs/runs.jsonl. `python -m engine.cli runs` lists run history, status and quality metrics."),
  bullet("The n8n error workflow records failed runs with the failed node and the error. During the build it logged real Gemini outages (timeouts, HTTP 503, free-tier quota)."),
  bullet("A template guard refuses an unknown template version; an integrity check fails the run if any template part is lost."),

  h("6. Limitations and assumptions"),
  bullet("The build used a free Gemini key. Google may use free-tier inputs to improve its products and caps each model at 20 requests per day. Real deal data needs a paid project approved by compliance (docs/data-handling.md)."),
  bullet("Judgement scores are model drafts. Deal origination, reputation checks and management-call items need an analyst."),
  bullet("Template choices: columns are 2022 to 2025 budget (2021 is on Source Extract); full loan book in row 38; row 14 holds the EBITDA reconciling item; AHL loan in L99. Template fixes (2025 FX lookup, F7, score dropdown) are applied and listed. CAC is blank because marketing spend is not disclosed."),
  bullet("Power Automate was not used: no Microsoft 365 licence or Excel on the build machine. The engine's HTTP API would work the same from Power Automate."),

  h("7. Next steps"),
  bullet("Run on two or three past AHL deals and compare with the analysts' screens; tune prompts and policy settings."),
  bullet("Connect a shared inbox or SharePoint folder as the trigger; move to a paid Gemini project or Vertex AI."),
  bullet("Add a second model provider (for example OpenRouter) to the fallback chain, so a full Google outage does not stop a run."),
];

const doc = new Document({
  creator: "Joseph Kyalo", title: "Handover note: automated TMS screening",
  styles: {
    default: { document: { run: { font: FONT, size: 22 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 24, bold: true, color: ACCENT },
        paragraph: { spacing: { before: 140, after: 50 }, keepNext: true, outlineLevel: 0 } },
    ],
  },
  numbering: { config: [
    { reference: "bul", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT,
      style: { paragraph: { indent: { left: 360, hanging: 240 } } } }] },
    { reference: "num", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT,
      style: { paragraph: { indent: { left: 360, hanging: 300 } } } }] },
  ] },
  sections: [{ properties: { page: { size: { width: PAGE_W, height: 16838 }, margin: { top: 900, bottom: 900, left: MARGIN, right: MARGIN } } }, children }],
});

const out = path.join(__dirname, "..", "Handover_Note.docx");
Packer.toBuffer(doc).then(b => { fs.writeFileSync(out, b); console.log("written", out); });
