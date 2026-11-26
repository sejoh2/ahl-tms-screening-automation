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

const plain = (text) => new Paragraph({ spacing: { after: 30 }, numbering: { reference: "bul", level: 0 }, children: [run(text)] });
const children = [
  new Paragraph({ spacing: { after: 40 }, children: [new TextRun({ text: "AgriWave screening automation: handover note", font: FONT, size: 30, bold: true, color: ACCENT })] }),
  new Paragraph({ spacing: { after: 140 }, children: [run("Joseph Kyalo, 26 November 2026. Code and documentation: ", { size: 19, color: "595959" }),
    new ExternalHyperlink({ link: F.repo_url, children: [new TextRun({ text: "github.com/sejoh2/ahl-tms-screening-automation", font: FONT, size: 19, style: "Hyperlink" })] }),
    run(" (private; I can share access).", { size: 19, color: "595959" })] }),

  h("What I built and why"),
  p("The brief asked for an automation that reads the AgriWave memo and financial statements and fills in the TMS screening template. I built that, but most of my time went into a second question: how does the analyst know which numbers in the filled template they can rely on? The memo and the audited accounts disagree in several places, so copying figures across would have produced a confident-looking template with wrong inputs."),
  p("The workflow runs in n8n, self-hosted in Docker. I didn't have a Microsoft 365 licence or Excel on my machine, so Power Automate wasn't an option, and n8n exports cleanly as JSON. Gemini reads the PDFs. The brief asked to keep code minimal, so the process itself (the order of steps, the Gemini calls, retries, fallbacks, routing and error handling) lives in n8n. I used Python only for the parts a no-code node can't be trusted with: checking the model's answers against the PDFs, the tie-outs, the rule-based scores, and writing into AHL's template without breaking it. Analysts use a web app to upload deals, follow each run and download the workbook; they never need n8n or a terminal. The same system runs online at ahl-tms-engine.onrender.com (free tier, so the first visit takes about a minute). The prompts, the list of checks, AHL's scoring guide and my writing rules sit in five skill files in the repository, so they can be changed without touching code."),

  h("How a run works"),
  p("The analyst uploads the two PDFs in the web app, which starts the n8n workflow. n8n asks Gemini twice in parallel, once for facts and claims and once for the financial tables, and every value has to come back with its page number and a verbatim quote. If Gemini fails after three retries, the engine tries three other models before giving up. The engine then confirms that each quote really is on the cited page and each number is printed there. On AgriWave all " + F.quotes.split("/")[0] + " quotes and " + F.numbers.split("/")[0] + " numbers checked out."),
  p("Next come " + F.checks_total + " checks: whether the statements add up, whether the memo's claims match the audited figures and AHL's own country list, and whether some figures are plausible at all. Code scores the six risk-matrix rows that have numeric thresholds. Gemini drafts the other twelve against AHL's guide text and must cite pages; those are marked DRAFT, and code caps any score the documents don't support (for example, a 3 on funding requirement needs a plan to absorb $20m of debt). The engine writes into AHL's template without touching its formulas, comments or dropdowns, adds an Exceptions & Sources sheet, and flags the run NEEDS_REVIEW while any High item is open."),

  h("What it found on AgriWave"),
  p("The draft score is " + F.score_pct + " (actively cultivate). It falls to " + F.down_pct + " if every judgement call is one notch lower, so I wouldn't take it to IC before the review. " + F.fail + " of the " + F.checks_total + " checks failed, " + F.high + " of them High. These are the ones I'd raise with management first:", { after: 40 }),
  plain("Capital efficiency is 21.8% on the audited 2024 figures, not the 32% in the memo. That moves the score from 3 to 2."),
  plain("Interest and fees at 65% of revenue would mean a 271% yield on the 2024 loan book. Most revenue is probably input sales, so NIM can't be worked out and I left that row blank."),
  plain("Reported EBITDA leaves out other operating income in 2023 to 2025, and the cash-flow statement doesn't reconcile to cash in any year."),
  plain("The 2025 budget has a subtotal error, a $600k gap in retained earnings, and only $1.0m of new debt against a $6m request."),
  plain("The memo asks for $10m of senior debt on page 1 and $6m of debt plus $4m of equity on page 3. I entered $6m in Funding Requested, since AHL lends."),
  plain("The memo calls Ghana Tier 2; AHL's Country Gating Screen has it as Tier 1."),
  plain("For 2X, 60% of clients are women, which meets the Products & Services criterion for lenders. The memo doesn't state the managers' gender, and I didn't guess it from names."),

  h("Controls and monitoring"),
  p("Every run saves its inputs, the model's answers, each check result and every cell it changed, and adds a line to a run log that the web app and the command line both read. The web app also shows the health of the engine, n8n and Gemini, and resumes a failed run with one button. When a run fails, an n8n error workflow records where and why. That happened for real this morning when Gemini was overloaded; the run was picked up again later from its last saved step, without re-reading the PDFs. A second live run answered by a different model gave the same " + F.checks_total + " check results. There are " + F.tests + " automated tests on recorded model output."),

  h("Limitations"),
  p("I used a free Gemini key because the data is fictitious. Google can use free-tier inputs to improve its products and allows 20 requests a day per model, so real deals need a paid project that compliance has approved. Judgement scores are drafts: deal origination, background checks and the management call still need an analyst. A few template choices are mine and are listed in the workbook: columns cover 2022 to the 2025 budget (2021 is on a separate sheet), row 38 holds the full loan book, row 14 holds the EBITDA reconciling item, and the AHL loan sits in L99. I also fixed three small template issues (the 2025 FX lookup, the formula in F7 and the score dropdown). Customer acquisition cost is blank because marketing spend isn't disclosed."),

  h("Next steps"),
  p("I'd test it on two or three past AHL deals and compare the results with the analysts' own screens. After that: trigger it from a shared inbox or SharePoint folder, move to a paid Gemini project, and add a second model provider, such as OpenRouter, so an outage at Google doesn't stop a run."),
];

const doc = new Document({
  creator: "Joseph Kyalo", title: "Handover note: automated TMS screening",
  styles: {
    default: { document: { run: { font: FONT, size: 22 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 24, bold: true, color: ACCENT },
        paragraph: { spacing: { before: 160, after: 60 }, keepNext: true, outlineLevel: 0 } },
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
