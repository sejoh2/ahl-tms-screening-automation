# Checks and findings

Generated from run `20261126T060009Z-14e1636a` by `scripts/findings_doc.py`. The check catalogue, tolerances and severity rules are in [`.claude/skills/financial-tieout/SKILL.md`](../.claude/skills/financial-tieout/SKILL.md).

**142 checks:** 94 passed, 37 failed (High 17, Medium 14, Low 6), 11 for information, 0 skipped.

## What passed

- Gross profit, EBIT, PBT and PAT tie to their line items in every year (PL-01, PL-04 to PL-06).
- Balance sheets 2021-2024 balance; equity and liability subtotals tie (BS-03 to BS-05, BS-07, BS-08).
- The memo's Selected Financials table matches the financial statements in every line and year (CL-01).
- Gross margin above 40% (CL-05), debt to equity 0.57x (CL-06), positive net income in each audited year (CL-07).
- Nigeria is Tier 1 in AHL's Country Gating Screen, as the memo says (CL-03).

## Findings (failed checks, High first)

| Severity | Check | Year | Finding and next step | Source |
|---|---|---|---|---|
| High | BS-06 | 2025F | 2025F current liabilities: lines sum to 1,550 vs 1,650 subtotal (100). Total liabilities and the balance sheet total carry the subtotal, not the lines. | FS p.3 |
| High | BS-09 | 2025F | 2025F retained earnings: opening 2,250 + PAT 2,000 - dividends 0 = 4,250 vs 3,650 closing (-600). No dividends or other reserve movements are disclosed. | FS p.3, FS p.1 |
| High | CF-02 | 2021 | 2021 cash flow does not reconcile: operating -448 + investing -150 + financing 300 = -298, but balance-sheet cash moved 200 (printed net movement 102). Request the audited cash-flow statement. | FS p.4, FS p.2 |
| High | CF-02 | 2022 | 2022 cash flow does not reconcile: operating 187 + investing -220 + financing 400 = 367, but balance-sheet cash moved 150 (printed net movement n/a). Request the audited cash-flow statement. | FS p.4, FS p.2 |
| High | CF-02 | 2023 | 2023 cash flow does not reconcile: operating 10 + investing -400 + financing 700 = 310, but balance-sheet cash moved 250 (printed net movement 300). Request the audited cash-flow statement. | FS p.4, FS p.2 |
| High | CF-02 | 2024 | 2024 cash flow does not reconcile: operating 180 + investing -290 + financing 1,090 = 980, but balance-sheet cash moved 500 (printed net movement 600). Request the audited cash-flow statement. | FS p.4, FS p.2 |
| High | CF-02 | 2025F | 2025F cash flow does not reconcile: operating 800 + investing -240 + financing 1,100 = 1,660, but balance-sheet cash moved 700 (printed net movement 860). Request the audited cash-flow statement. | FS p.4, FS p.2 |
| High | CL-02 | memo | Funding amount is stated differently: "$10 million in senior debt" (Memo p.1); "$10 million in equity and senior secured debt" (Memo p.3). Use of proceeds totals $10m, of which $6m senior secured debt and $4m equity. AHL lends, so B8 uses the $6m debt request. Confirm the ask and the instrument with management. | Memo p.1, Memo p.3 |
| High | CL-03 | Ghana | Memo says Ghana is Tier 2 for AHL; AHL's Country Gating Screen lists Ghana as Tier 1. | Memo p.4, Template: Country Gating Screen |
| High | CL-04 | 2024 | Memo claims $320,000 net margin per $1m of capital (32.0%). Audited 2024: PAT 1,200 / (equity 3,500 + borrowings 2,000) = 21.8%. This moves the Capital Efficiency score from 3 (>30%) to 2 (17.5-30%). | Memo p.3, FS p.1, FS p.3 |
| High | PB-01 | 2022 | 2022 implied loan yield 474%: interest and fees at the lowest stated share (65% of revenue 6,200 = 4,030) over an average loan book of 850. No loan pricing is disclosed to support this. Either most revenue is input sales (cost of sales includes inputs, FS Note 3) or the book is understated. Ask for revenue by stream and the loan pricing schedule. | FS p.1, FS p.5 |
| High | PB-01 | 2023 | 2023 implied loan yield 353%: interest and fees at the lowest stated share (65% of revenue 8,700 = 5,655) over an average loan book of 1,600. No loan pricing is disclosed to support this. Either most revenue is input sales (cost of sales includes inputs, FS Note 3) or the book is understated. Ask for revenue by stream and the loan pricing schedule. | FS p.1, FS p.5 |
| High | PB-01 | 2024 | 2024 implied loan yield 271%: interest and fees at the lowest stated share (65% of revenue 12,500 = 8,125) over an average loan book of 3,000. No loan pricing is disclosed to support this. Either most revenue is input sales (cost of sales includes inputs, FS Note 3) or the book is understated. Ask for revenue by stream and the loan pricing schedule. | FS p.1, FS p.5 |
| High | PB-01 | 2025F | 2025F implied loan yield 226%: interest and fees at the lowest stated share (65% of revenue 17,000 = 11,050) over an average loan book of 4,900. No loan pricing is disclosed to support this. Either most revenue is input sales (cost of sales includes inputs, FS Note 3) or the book is understated. Ask for revenue by stream and the loan pricing schedule. | FS p.1, FS p.5 |
| High | PL-03 | 2023 | 2023 EBITDA: line items sum to 1,410 vs 1,350 reported (-60). The gap equals other operating income (60), so it appears to be left out of reported EBITDA. Template EBITDA is reconciled to the reported figure (row 14). Confirm with the CFO which figure the auditor signed. | FS p.1 |
| High | PL-03 | 2024 | 2024 EBITDA: line items sum to 2,180 vs 2,100 reported (-80). The gap equals other operating income (80), so it appears to be left out of reported EBITDA. Template EBITDA is reconciled to the reported figure (row 14). Confirm with the CFO which figure the auditor signed. | FS p.1 |
| High | PL-03 | 2025F | 2025F EBITDA: line items sum to 3,140 vs 3,000 reported (-140). Template EBITDA is reconciled to the reported figure (row 14). Confirm with the CFO which figure the auditor signed. | FS p.1 |
| Medium | BS-02 | 2024 | 2024 'Total current assets' 4,250 matches neither the sum of the lines shown under it (5,550, which include non-current loan receivables) nor the sum excluding them (4,450). Total assets ties to the line items, so the subtotal is the error. | FS p.2 |
| Medium | BS-08 | 2025F | 2025F printed totals do not balance: total assets 8,500 vs equity + liabilities 8,600 (100). The line items do balance (8,500 = 8,500), so the error is in a printed subtotal (see BS-06). The template sums line items and balances. | FS p.2, FS p.3 |
| Medium | CF-01 | 2021 | 2021 operating cash flow printed -48 vs -448 from its lines. | FS p.4 |
| Medium | CF-01 | 2022 | 2022 operating cash flow printed -263 vs 187 from its lines. | FS p.4 |
| Medium | PB-02 | 2021 | 2021 non-current loan receivables 200 although loans are 9-month seasonal loans repaid at harvest. Under IAS 1 these would be current unless repayment is expected after 12 months. Ask for the ageing and any rescheduled loans. | FS p.2, Memo p.1 |
| Medium | PB-02 | 2022 | 2022 non-current loan receivables 300 although loans are 9-month seasonal loans repaid at harvest. Under IAS 1 these would be current unless repayment is expected after 12 months. Ask for the ageing and any rescheduled loans. | FS p.2, Memo p.1 |
| Medium | PB-02 | 2023 | 2023 non-current loan receivables 600 although loans are 9-month seasonal loans repaid at harvest. Under IAS 1 these would be current unless repayment is expected after 12 months. Ask for the ageing and any rescheduled loans. | FS p.2, Memo p.1 |
| Medium | PB-02 | 2024 | 2024 non-current loan receivables 1,100 although loans are 9-month seasonal loans repaid at harvest. Under IAS 1 these would be current unless repayment is expected after 12 months. Ask for the ageing and any rescheduled loans. | FS p.2, Memo p.1 |
| Medium | PB-02 | 2025F | 2025F non-current loan receivables 1,200 although loans are 9-month seasonal loans repaid at harvest. Under IAS 1 these would be current unless repayment is expected after 12 months. Ask for the ageing and any rescheduled loans. | FS p.2, Memo p.1 |
| Medium | PB-04 | 2021 | 2021 effective tax rate 57% vs Nigeria statutory 30% (Nigeria Tax Act 2025; PwC Worldwide Tax Summaries - Nigeria, Taxes on corporate income). Ask for the tax computation and any incentives or losses used. | FS p.1 |
| Medium | PB-04 | 2024 | 2024 effective tax rate 14% vs Nigeria statutory 30% (Nigeria Tax Act 2025; PwC Worldwide Tax Summaries - Nigeria, Taxes on corporate income). Ask for the tax computation and any incentives or losses used. | FS p.1 |
| Medium | PB-04 | 2025F | 2025F effective tax rate 7% vs Nigeria statutory 30% (Nigeria Tax Act 2025; PwC Worldwide Tax Summaries - Nigeria, Taxes on corporate income). Ask for the tax computation and any incentives or losses used. | FS p.1 |
| Medium | PB-07 | 2024 | Memo translates at 1 USD = 1,200 NGN (Dec 2024); AHL's Currency Data year-end rate is 1,540 (22% apart). USD figures depend on this rate; ask for the NGN accounts and the rate source. | Memo p.2, Template: Currency Data |
| Medium | PB-08 | 2025F | The 2025F budget adds 1,000 of borrowings, not the 6,000 requested. Ask for a budget that includes the facility, its interest cost and the loan-book growth it funds. | FS p.3 |
| Low | BS-11 | 2024 | 2024 PPE roll-forward: opening 420 + capex 250 - depreciation 300 = 370 vs 500 closing. Depreciation includes right-of-use assets, so a ±25% band is used. Ask for the fixed-asset register. | FS p.2 |
| Low | BS-11 | 2025F | 2025F PPE roll-forward: opening 500 + capex 180 - depreciation 380 = 300 vs 80 closing. Depreciation includes right-of-use assets, so a ±25% band is used. Ask for the fixed-asset register. | FS p.2 |
| Low | CF-06 | 2023 | 2023 tax paid 200 vs 240 implied by the tax charge and the movement in the tax liability. | FS p.1, FS p.4 |
| Low | CF-06 | 2024 | 2024 tax paid 250 vs 200 implied by the tax charge and the movement in the tax liability. | FS p.1, FS p.4 |
| Low | CF-06 | 2025F | 2025F tax paid 150 vs 130 implied by the tax charge and the movement in the tax liability. | FS p.1, FS p.4 |
| Low | PB-06 | memo | Women reached (210,000) + youth reached (140,000) = 350,000, exactly the 350,000 farmers served. That implies no woman client is also a youth client. Ask how the counts are defined. | Memo p.3 |

## For information (no pass/fail by design)

| Check | Year | Value |
|---|---|---|
| CF-01 | 2023 | 2023 operating cash flow is not reported (printed as a dash). Rebuilt from its lines: 10. |
| CF-01 | 2024 | 2024 operating cash flow is not reported (printed as a dash). Rebuilt from its lines: 180. |
| CF-01 | 2025F | 2025F operating cash flow is not reported (printed as a dash). Rebuilt from its lines: 800. |
| CL-08 | memo | The CFO previously worked at KPMG, which audits the accounts. Ask when the CFO left and whether the audit partner or team overlap (auditor independence). |
| PB-03 | 2022 | 2022 cost of risk: ECL charge 177 / average loan book 850 = 20.8%. Compare with PAR30/90 and write-offs in DD. |
| PB-03 | 2023 | 2023 cost of risk: ECL charge 450 / average loan book 1,600 = 28.1%. Compare with PAR30/90 and write-offs in DD. |
| PB-03 | 2024 | 2024 cost of risk: ECL charge 450 / average loan book 3,000 = 15.0%. Compare with PAR30/90 and write-offs in DD. |
| PB-03 | 2025F | 2025F cost of risk: ECL charge 650 / average loan book 4,900 = 13.3%. Compare with PAR30/90 and write-offs in DD. |
| PB-05 | 2024 | MarketLink volume 1,200,000 t / 350,000 farmers = 3.4 t per farmer. Verify with MarketLink sales records and processor invoices. |
| PB-09 | 2024 | Technology & platform rose from 307 to 750 in 2024 (+144%). Ask what drove it. |
| PB-09 | 2023 | ECL charge rose from 177 to 450 in 2023 (+154%). Ask what drove it. |
