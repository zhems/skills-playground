# summary.json schema (v1)

`summary.json` sits next to `REPORT.md` and holds the report's key figures and judgements in a
fixed shape, so later steps (the `investment-assessment` skill, cross-company comparisons, re-checks
after a price move) read data instead of parsing prose. It must agree with `REPORT.md`; when the
two differ, fix the JSON.

Workflow: `python3 scripts/summary.py draft DIR` pre-fills the script-derived fields → you correct
them with the **verified** figures from Step 2 (filing beats script; e.g. debt principal, share count
across all classes, ADR conversion) and fill every `null` judgement field → `python3 scripts/summary.py
check DIR` validates it and writes each scenario's computed value back into the file.

## Conventions
- **Money**: keys ending `_m` are millions of the **reporting currency** (RMB for Alibaba), except
  `market_cap_m_quote` / `enterprise_value_m_quote` (millions of the quote currency).
- **Per share**: keys ending `_ps` and `quote.price` are in the **quote currency**, per `shares.unit`
  (share or ADS).
- **Ratios** are decimals (0.177 = 17.7%). Multiples are plain numbers (20.5 = 20.5x).
- `reporting.fx_per_quote`: reporting-currency units per one quote-currency unit (6.654 for RMB per
  US$; 1.0 when the same).
- Unknown → `null`, never a guess. Every text item that cites a number names its period and source
  tag, as in the report.

## Fields
| Key | Content |
|---|---|
| `schema_version`, `ticker`, `name`, `as_of`, `depth`, `report` | Identity; `as_of` = research date |
| `sector`, `industry`, `listing_country`, `operations_country` | `operations_country` = where most revenue/assets are (drives the country premium) |
| `themes` | 1–4 short tags for the exposures that decide the thesis, e.g. `"AI data-center capex"`, `"China consumer"`, `"US-China tech controls"`. Use the same wording across companies so overlaps show up |
| `quote` | `price`, `price_date`, `currency`, `source` |
| `reporting` | `currency`, `fx_per_quote`, `fx_date`, `latest_period`, `fiscal_year_end` |
| `shares` | `unit`, `outstanding_m` (all classes, in `unit`s), `diluted_m`, `potential_dilution_m` (warrants, converts, preferred), `note` |
| `capital` | `market_cap_m_quote`, `cash_and_investments_m`, `debt_m` (principal from the filing), `net_cash_m` (negative = net debt; subtract minorities/preferred if material, and say so in `other_assets_note`), `other_assets_m` (equity stakes etc. not in cash, at book unless better evidence), `other_assets_note`, `enterprise_value_m_quote` |
| `ttm` | `period_end`, `revenue_m`, `revenue_growth_latest_q`, `gross_margin`, `operating_margin`, `fcf_m`, `sbc_m`, `capex_m`, `net_income_m` |
| `history` | Revenue/FCF CAGRs (3/5/10y) and 3y diluted-share CAGR |
| `quality` | `roic`, `roic_ex_goodwill`, `piotroski`, `altman_z2`, `accruals_ratio`, `net_debt_to_ebitda`, `ocf_to_net_income` |
| `valuation` | `pe_ttm` + `pe_ttm_basis`, `pe_forward` (say vendor basis), `ev_ebit`, `p_fcf`, `fcf_yield`, `fcf_yield_after_sbc`, `risk_free`, `discount_rate`, `reverse_dcf_implied_fcf_cagr`, `required_steady_fcf_m`, `priced_in` (one sentence: what the price assumes) |
| `consensus` | `revenue_next_fy_m`, `revenue_fy2_m`, `eps_next_fy`, `eps_fy2`, `eps_fy2_change_90d`, `target_mean_ps`, `buy_ratings_pct`, `basis_note` |
| `thesis` | `summary` (the three-line thesis), `deciding_question` (the single question that decides whether the price is right) |
| `opportunities` | 3–5 × `{text, evidence, source}`; `evidence` is the number |
| `risks` | 3–5 × `{text, evidence, source, category}`; category ∈ valuation, financial, competitive, regulatory, geopolitical, execution, governance, other; ranked by likelihood × impact |
| `flags` | Every script flag (plus any you added) × `{flag, status, note}`; status ∈ confirmed, explained, unresolved |
| `scenarios` | See below |
| `kpis` | 5–8 × `{kpi, current, breaker, source}`: the thesis-breaker table from §14 |
| `catalysts` | `{date, event}`; date may be approximate ("early 2027") |
| `data_caveats`, `open_questions` | Strings |

## Scenarios (standard basis)
All companies use the same method so their values can be compared. Horizon `horizon_years` (default
3) ends at `target_fy`: the fiscal year ending nearest to `as_of` + 3 years.

```json
"scenarios": {
  "horizon_years": 3, "target_fy": "FY2029",
  "method_note": "why this exit metric and multiple range",
  "bear": {
    "narrative": "what happens, in one or two sentences",
    "revenue_m": 85000,               // target_fy revenue, reporting ccy millions
    "exit_metric": "fcf_after_sbc",   // fcf_after_sbc | ebit | revenue — same in all three cases
    "exit_margin": 0.12,              // margin of that metric on revenue_m (null for revenue)
    "exit_multiple": 30,              // EV / exit metric the market would pay at the horizon
    "cum_fcf_after_sbc_m": 26000,     // FCF minus SBC summed over the N years (negative = burn)
    "shares_m": 1700,                 // share count at the horizon, in shares.unit
    "other_assets_m": 0               // equity stakes etc. at the horizon (haircut in bear if relevant)
  },
  "base": { ... }, "bull": { ... }
}
```

Value per share at the horizon = (exit metric × multiple + current net cash + cumulative FCF after
SBC + other assets) ÷ fx_per_quote ÷ shares_m. `summary.py check` computes it and stores
`computed: {exit_metric_m, ev_m, equity_m, value_ps, return_total, return_ann}`.

Rules that keep cases comparable:
- **Cash retained.** Buybacks and dividends stay in cash, so `shares_m` never falls for buybacks. It
  rises for warrants, converts, placements and stock-funded M&A. SBC is already a cash cost in FCF
  after SBC, so don't add SBC dilution to the share count as well.
- **Exit metric.** `fcf_after_sbc` for capital-light companies whose FCF is representative. `ebit` when
  FCF at the horizon is distorted by a capex cycle (GAAP EBIT already deducts SBC and depreciation).
  `revenue` only for companies that aren't yet profitable. Use one metric for all three cases.
- **Exit multiple.** Anchor it to the company's own history and its peers at the stated growth rate
  at the horizon (not today's). Multiples fall as growth slows. Say what you anchored to in
  `method_note`.
- **Base case = consensus** where consensus exists (state where you depart from it). Bear and bull
  are plausible outcomes (roughly 10th–90th percentile), not extremes.
- No probabilities here: research stays neutral. `investment-assessment` assigns them.
