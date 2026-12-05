#!/usr/bin/env python3
"""Machine-readable summary of a research folder (summary.json), for later assessment and
cross-company comparison. Stdlib only. Schema: references/summary-schema.md.

Usage:
    python3 summary.py draft DIR     # pre-fill DIR/summary.json from DIR/data/*.json (never overwrites;
                                     # writes summary.draft.json if summary.json exists)
    python3 summary.py check DIR     # validate DIR/summary.json, compute the standard scenario values,
                                     # write them back under scenarios.<case>.computed and print a table

Standard scenario method ("cash retained", horizon N years, default 3):
    exit metric  = revenue_m × exit_margin   (fcf_after_sbc or ebit), or revenue_m itself (revenue)
    EV at N      = exit metric × exit_multiple
    equity at N  = EV + current net cash + cumulative FCF after SBC over the N years + other assets
    value / share at N (quote ccy) = equity / fx_per_quote / shares_m
Buybacks and dividends are treated as cash kept (so shares_m excludes buybacks but includes
dilution from warrants, converts and acquisitions); SBC is a cash cost (FCF after SBC), so do not
also add SBC dilution to shares_m. Annualised return = (value / price)^(1/N) − 1.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCHEMA_VERSION = 1
CASES = ("bear", "base", "bull")
EXIT_METRICS = ("fcf_after_sbc", "ebit", "revenue")
FLAG_STATUS = ("confirmed", "explained", "unresolved")
RISK_CATEGORIES = ("valuation", "financial", "competitive", "regulatory", "geopolitical", "execution",
                   "governance", "other")
M = 1e6


def _m(v):
    return round(v / M, 1) if isinstance(v, (int, float)) else None


def _r(v, nd=4):
    return round(v, nd) if isinstance(v, (int, float)) else None


def _load(p: Path) -> dict:
    try:
        return json.loads(p.read_text())
    except FileNotFoundError:
        return {}


# ------------------------------------------------------------------ draft

def draft(d: Path) -> dict:
    f = _load(d / "data/fundamentals.json")
    m = _load(d / "data/market.json")
    if not f and not m:
        raise SystemExit(f"No data/fundamentals.json or data/market.json in {d}")
    ttm = f.get("ttm") or {}
    years = f.get("years") or []
    y = years[-1] if years else {}
    lb = {k: v.get("value") for k, v in (f.get("latest_balance") or {}).items()}
    g = f.get("growth") or {}
    sc = f.get("scores") or {}
    sv = m.get("sec_valuation") or {}
    rd = m.get("reverse_dcf") or {}
    rep_ccy = f.get("currency") or m.get("sec_currency") or m.get("currency")
    q_ccy = m.get("currency") or "USD"
    price, mcap = m.get("price"), m.get("market_cap")
    shares_q = mcap / price if mcap and price else m.get("shares_outstanding")
    caveats = []
    sec_mcap = sv.get("Market cap")
    if sec_mcap and mcap and abs(sec_mcap / mcap - 1) > 0.1:
        caveats.append(f"market.py computed market cap {sec_mcap / 1e9:,.1f}B vs vendor {mcap / 1e9:,.1f}B (>10% apart): "
                       "SEC-computed multiples in 03_market.md use the wrong share count; verify shares across all classes.")
    if rep_ccy != q_ccy:
        caveats.append(f"Financials in {rep_ccy}, quote in {q_ccy}: set reporting.fx_per_quote and shares.unit (e.g. ADS).")
    cash = (lb.get("cash") or 0) + (lb.get("st_investments") or 0)
    debt = y.get("total_debt")
    disc = m.get("discount_rate")
    req = (rd.get("required_steady_fcf") or {})
    req_base = next((v for k, v in req.items() if disc and abs(float(k.strip("%")) / 100 - disc) < 1e-6), None)
    impl = rd.get("implied_growth") or {}
    impl_base = next((v for k, v in impl.items() if disc and abs(float(k.strip("%")) / 100 - disc) < 1e-6), None)
    est = {e.get("period"): e for e in m.get("estimates") or [] if e.get("horizon") == "fiscal year"}
    fy = sorted(est)[:2]
    an = m.get("analyst") or {}
    ratings = an.get("ratings") or {}
    nrat = sum(v for v in ratings.values() if v)
    scen = {"narrative": None, "revenue_m": None, "exit_metric": None, "exit_margin": None, "exit_multiple": None,
            "cum_fcf_after_sbc_m": None, "shares_m": None, "other_assets_m": None}
    return {
        "schema_version": SCHEMA_VERSION,
        "ticker": m.get("ticker") or f.get("company", {}).get("ticker"),
        "name": m.get("name") or (f.get("company") or {}).get("name"),
        "as_of": "-".join(d.name.split("-")[-3:]),
        "depth": None,
        "report": "REPORT.md",
        "sector": m.get("sector"), "industry": m.get("industry"),
        "listing_country": m.get("country"), "operations_country": None,
        "themes": [],
        "quote": {"price": price, "price_date": m.get("price_date"), "currency": q_ccy, "source": m.get("source")},
        "reporting": {"currency": rep_ccy, "fx_per_quote": 1.0 if rep_ccy == q_ccy else None, "fx_date": None,
                      "latest_period": ttm.get("period_end") or y.get("fye"), "fiscal_year_end": y.get("fye")},
        "shares": {"unit": "share", "outstanding_m": _m(shares_q), "diluted_m": _m(y.get("shares_diluted")),
                   "potential_dilution_m": None, "note": None},
        "capital": {"market_cap_m_quote": _m(mcap), "cash_and_investments_m": _m(cash), "debt_m": _m(debt),
                    "net_cash_m": _m(cash - debt) if debt is not None else None, "other_assets_m": None,
                    "other_assets_note": None,
                    "enterprise_value_m_quote": _m(mcap - (cash - debt)) if mcap and debt is not None and rep_ccy == q_ccy else None},
        "ttm": {"period_end": ttm.get("period_end"), "revenue_m": _m(ttm.get("revenue")), "revenue_growth_latest_q": None,
                "gross_margin": _r(ttm.get("gross_margin")), "operating_margin": _r(ttm.get("operating_margin")),
                "fcf_m": _m(ttm.get("fcf")), "sbc_m": _m(ttm.get("sbc")), "capex_m": _m(ttm.get("capex")),
                "net_income_m": _m(ttm.get("net_income"))},
        "history": {k: _r(g.get(k)) for k in ("revenue_cagr_3y", "revenue_cagr_5y", "revenue_cagr_10y", "fcf_cagr_3y",
                                              "fcf_cagr_5y", "shares_diluted_cagr_3y")},
        "quality": {"roic": _r(y.get("roic")), "roic_ex_goodwill": _r(y.get("roic_tangible")),
                    "piotroski": sc.get("piotroski_f"), "altman_z2": _r(sc.get("altman_z2"), 2),
                    "accruals_ratio": _r(y.get("accruals_ratio")), "net_debt_to_ebitda": _r(y.get("net_debt_to_ebitda"), 2),
                    "ocf_to_net_income": _r(y.get("cash_conversion"), 2)},
        "valuation": {"pe_ttm": _r(sv.get("P/E"), 1), "pe_ttm_basis": "GAAP, computed", "pe_forward": None,
                      "ev_ebit": _r(sv.get("EV/EBIT"), 1), "p_fcf": _r(sv.get("P/FCF"), 1),
                      "fcf_yield": _r(sv.get("FCF yield")), "fcf_yield_after_sbc": _r(sv.get("FCF yield after SBC")),
                      "risk_free": (m.get("risk_free") or {}).get("value") / 100 if m.get("risk_free") else None,
                      "discount_rate": disc, "reverse_dcf_implied_fcf_cagr": _r(impl_base),
                      "required_steady_fcf_m": _m(req_base), "priced_in": None},
        "consensus": {"revenue_next_fy_m": _m(est[fy[0]].get("rev_avg")) if fy else None,
                      "revenue_fy2_m": _m(est[fy[1]].get("rev_avg")) if len(fy) > 1 else None,
                      "eps_next_fy": est[fy[0]].get("eps_avg") if fy else None,
                      "eps_fy2": est[fy[1]].get("eps_avg") if len(fy) > 1 else None,
                      "eps_fy2_change_90d": None, "target_mean_ps": an.get("target_mean"),
                      "buy_ratings_pct": _r(((ratings.get("strong_buy") or 0) + (ratings.get("buy") or 0)) / nrat, 3) if nrat else None,
                      "basis_note": "vendor basis"},
        "thesis": {"summary": None, "deciding_question": None},
        "opportunities": [], "risks": [],
        "flags": [{"flag": t, "status": None, "note": None} for t in (f.get("flags") or {}).get("risks", [])],
        "scenarios": {"horizon_years": 3, "target_fy": None, "method_note": None,
                      **{c: dict(scen) for c in CASES}},
        "kpis": [], "catalysts": [],
        "data_caveats": caveats + [n for n in (m.get("notes") or []) + (f.get("notes") or []) if "WARNING" in n or "STALE" in n],
        "open_questions": [],
    }


# ------------------------------------------------------------------ scenario math

def scenario_value(s: dict, sc: dict, price: float | None = None) -> dict:
    """Value per share at the horizon for one scenario, on the standard cash-retained basis."""
    n = (s.get("scenarios") or {}).get("horizon_years") or 3
    fx = (s.get("reporting") or {}).get("fx_per_quote") or 1.0
    net_cash = (s.get("capital") or {}).get("net_cash_m") or 0.0
    metric = sc["revenue_m"] if sc["exit_metric"] == "revenue" else sc["revenue_m"] * sc["exit_margin"]
    ev = metric * sc["exit_multiple"]
    equity = ev + net_cash + (sc.get("cum_fcf_after_sbc_m") or 0.0) + (sc.get("other_assets_m") or 0.0)
    vps = equity / fx / sc["shares_m"]
    price = price if price is not None else (s.get("quote") or {}).get("price")
    out = {"exit_metric_m": round(metric, 1), "ev_m": round(ev, 1), "equity_m": round(equity, 1),
           "value_ps": round(vps, 2)}
    if price:
        out["return_total"] = round(vps / price - 1, 4)
        out["return_ann"] = round((vps / price) ** (1 / n) - 1, 4) if vps > 0 else -1.0
    return out


# ------------------------------------------------------------------ check

def _req(errors, obj, path):
    cur = obj
    for k in path.split("."):
        if not isinstance(cur, dict) or cur.get(k) in (None, "", []):
            errors.append(f"missing: {path}")
            return None
        cur = cur[k]
    return cur


def check(d: Path) -> int:
    p = d / "summary.json"
    s = _load(p)
    if not s:
        raise SystemExit(f"{p} not found; run `summary.py draft {d}` first")
    errors, warns = [], []
    for k in ("ticker", "as_of", "quote.price", "quote.price_date", "quote.currency", "reporting.currency",
              "reporting.fx_per_quote", "shares.outstanding_m", "capital.net_cash_m", "ttm.revenue_m",
              "valuation.discount_rate", "thesis.summary", "thesis.deciding_question", "scenarios.target_fy"):
        _req(errors, s, k)
    for k, lo in (("opportunities", 3), ("risks", 3), ("kpis", 5)):
        if len(s.get(k) or []) < lo:
            errors.append(f"{k}: need at least {lo} entries (have {len(s.get(k) or [])})")
    for i, r in enumerate(s.get("risks") or []):
        if r.get("category") not in RISK_CATEGORIES:
            errors.append(f"risks[{i}].category must be one of {RISK_CATEGORIES}")
    for i, fl in enumerate(s.get("flags") or []):
        if fl.get("status") not in FLAG_STATUS:
            errors.append(f"flags[{i}].status must be one of {FLAG_STATUS} ({fl.get('flag', '')[:50]}…)")
    for i, k in enumerate(s.get("kpis") or []):
        if not k.get("breaker"):
            errors.append(f"kpis[{i}] needs a breaker threshold")
    sh, q = s.get("shares") or {}, s.get("quote") or {}
    cap = s.get("capital") or {}
    if sh.get("outstanding_m") and q.get("price") and cap.get("market_cap_m_quote"):
        implied = sh["outstanding_m"] * q["price"]
        if abs(implied / cap["market_cap_m_quote"] - 1) > 0.05:
            warns.append(f"price × shares ({implied:,.0f}M) differs >5% from market_cap_m_quote "
                         f"({cap['market_cap_m_quote']:,.0f}M): check share count / ADS ratio")
    sc_all = s.get("scenarios") or {}
    results = {}
    for c in CASES:
        sc = sc_all.get(c) or {}
        miss = [k for k in ("narrative", "revenue_m", "exit_metric", "exit_multiple", "cum_fcf_after_sbc_m", "shares_m")
                if sc.get(k) is None]
        if sc.get("exit_metric") not in EXIT_METRICS:
            miss.append(f"exit_metric∈{EXIT_METRICS}")
        elif sc["exit_metric"] != "revenue" and sc.get("exit_margin") is None:
            miss.append("exit_margin")
        if miss:
            errors.append(f"scenarios.{c}: missing {', '.join(miss)}")
            continue
        sc["computed"] = results[c] = scenario_value(s, sc)
        if sh.get("outstanding_m") and sc["shares_m"] < sh["outstanding_m"] * 0.98:
            warns.append(f"scenarios.{c}.shares_m is below current shares: buybacks belong in cash, not share count")
    if len(results) == 3 and not (results["bear"]["value_ps"] <= results["base"]["value_ps"] <= results["bull"]["value_ps"]):
        warns.append("scenario values are not ordered bear ≤ base ≤ bull")
    metrics = {sc_all.get(c, {}).get("exit_metric") for c in CASES} - {None}
    if len(metrics) > 1:
        warns.append(f"scenarios mix exit metrics {metrics}: use one metric across cases")

    if results:
        p.write_text(json.dumps(s, indent=2, ensure_ascii=False) + "\n")
    n = sc_all.get("horizon_years") or 3
    ccy = q.get("currency", "")
    print(f"# {s.get('ticker')} summary.json check — price {q.get('price')} {ccy} ({q.get('price_date')}), "
          f"horizon {n}y to {sc_all.get('target_fy')}")
    if results:
        print("\n| Case | Exit metric (M) | × | EV (M) | Equity (M) | Value/share | Total | Annualised |")
        print("|---|---|---|---|---|---|---|---|")
        for c, r in results.items():
            sc = sc_all[c]
            print(f"| {c} | {sc['exit_metric']} {r['exit_metric_m']:,.0f} | {sc['exit_multiple']}x | {r['ev_m']:,.0f} | "
                  f"{r['equity_m']:,.0f} | {r['value_ps']:,.2f} {ccy} | {r.get('return_total', 0):+.1%} | "
                  f"{r.get('return_ann', 0):+.1%} |")
    for w in warns:
        print(f"WARNING: {w}")
    for e in errors:
        print(f"ERROR: {e}")
    print("OK" if not errors else f"{len(errors)} error(s)")
    return 1 if errors else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["draft", "check"])
    ap.add_argument("dir")
    a = ap.parse_args()
    d = Path(a.dir).expanduser()
    if a.cmd == "draft":
        out = d / ("summary.draft.json" if (d / "summary.json").exists() else "summary.json")
        out.write_text(json.dumps(draft(d), indent=2, ensure_ascii=False, default=str) + "\n")
        print(f"wrote {out}")
    else:
        sys.exit(check(d))


if __name__ == "__main__":
    main()
