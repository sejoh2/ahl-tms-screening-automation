---
name: analyst-writing
description: Writing rules for every human-readable output of the screening pipeline (cell comments, exception messages, README, handover note). Plain, numbers-first credit-analyst English. Use before writing or editing any text a reviewer at AHL will read.
---

# Analyst writing rules

Readers are AHL investment, portfolio and compliance staff. They know credit and want the number, the source and the consequence.

## Rules

1. **Number first, then source, then meaning.** "PBT $1.4m (FS p.1, 2024), below the $3m level for a 3."
2. **One claim per sentence.** Short sentences. Active voice.
3. **Name the source** for every figure: `Memo p.3` or `FS p.2`. Calculations name their inputs.
4. **Say what is unknown.** Use "not stated", "unverified (per memo)" or "to confirm on management call". Never smooth a gap over.
5. **Separate fact, claim and view.** Fact: the audited figure. Claim: what the memo says. View: the analyst's reading, marked "View:".
6. **Units every time.** USD '000 in Financial Overview; full USD in B8; percentages to one decimal.
7. **No people inferences.** Describe roles, tenure and employers as stated. Never infer gender, nationality or ethnicity from a name.
8. **British/Kenyan spelling** (organisation, programme), matching AHL's template.

## Banned words and patterns

Delete on sight: *robust* (unless quoting), *leverage* as a verb, *seamless*, *cutting-edge*, *state-of-the-art*, *delve*, *crucial*, *pivotal*, *comprehensive*, *holistic*, *synergy*, *unlock*, *empower*, *journey*, *landscape*, *ecosystem* (unless literal), *game-changer*, *in today's fast-paced*, *it is worth noting*, *it's important to note*, *furthermore/moreover* chains, *not only … but also*, rhetorical questions, emoji, exclamation marks, and three-item lists added only for rhythm.

## Templates

**Exception:** `<What>: <expected> vs <actual> (<diff>). <Why it matters>. <Next step>.`

**Score comment (column E):** `<Score basis>. <Evidence, source>. <What would change it>.` Example: `Rule: L3Y average USD revenue growth 37.7% (> 30%). FS p.1: 2022 29.2%, 2023 40.3%, 2024 43.7%. Would fall to 2 if 2025 growth is below 30% and the average drops.`

**Handover note:** max 2 pages. Sections: Purpose · What was built · How it works · Results on AgriWave · Controls and monitoring · Limitations and assumptions · Next steps. Tables over paragraphs where it saves space.

## Self-check before publishing

- [ ] Every number has a source or a named calculation.
- [ ] No banned words (`python -m engine.cli lint-text <file>` checks this).
- [ ] Each paragraph would still be useful if it were the only one read.
