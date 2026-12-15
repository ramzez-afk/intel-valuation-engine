# valuation.py
import os
import pandas as pd
import numpy as np
from config import SCENARIOS, DEFAULT_TAX_RATE, DEFAULT_TERMINAL_GROWTH, PROJECTION_YEARS


def run_trading_comps(df_comps: pd.DataFrame, target_ticker: str) -> tuple[pd.DataFrame, dict]:
    """Calculate Enterprise Value, trading multiples, and implied valuation for any target."""
    target = target_ticker.upper().strip()
    df = df_comps.copy()

    df["EV ($B)"] = df["Market Cap ($B)"] + df["Total Debt ($B)"] - df["Total Cash ($B)"]
    df["EV / Revenue"] = np.where(
        df["LTM Revenue ($B)"] > 0, df["EV ($B)"] / df["LTM Revenue ($B)"], np.nan
    )
    df["EV / EBITDA"] = np.where(
        df["LTM EBITDA ($B)"] > 0, df["EV ($B)"] / df["LTM EBITDA ($B)"], np.nan
    )

    target_rows = df[df["Ticker"] == target]
    if target_rows.empty:
        raise ValueError(f"Target ticker '{target}' not found in comps dataset.")

    target_row = target_rows.iloc[0]
    peers = df[df["Ticker"] != target]

    peer_medians = {
        "EV / Revenue": float(peers["EV / Revenue"].median()) if not peers.empty else np.nan,
        "EV / EBITDA": float(peers["EV / EBITDA"].median()) if not peers.empty else np.nan,
        "Trailing P/E": float(pd.to_numeric(peers["Trailing P/E"], errors="coerce").median()) if not peers.empty else np.nan,
        "Forward P/E": float(pd.to_numeric(peers["Forward P/E"], errors="coerce").median()) if not peers.empty else np.nan,
    }

    implied_shares_b = target_row["Market Cap ($B)"] / target_row["Price ($)"]

    # Implied Price via EV / Revenue
    if pd.notna(peer_medians["EV / Revenue"]) and target_row["LTM Revenue ($B)"] > 0:
        implied_ev_rev = target_row["LTM Revenue ($B)"] * peer_medians["EV / Revenue"]
        implied_eq_val_rev = implied_ev_rev - target_row["Total Debt ($B)"] + target_row["Total Cash ($B)"]
        implied_price_rev = round(implied_eq_val_rev / implied_shares_b, 2)
    else:
        implied_price_rev = None

    # Implied Price via EV / EBITDA
    if pd.notna(peer_medians["EV / EBITDA"]) and target_row["LTM EBITDA ($B)"] > 0:
        implied_ev_ebitda = target_row["LTM EBITDA ($B)"] * peer_medians["EV / EBITDA"]
        implied_eq_val_ebitda = implied_ev_ebitda - target_row["Total Debt ($B)"] + target_row["Total Cash ($B)"]
        implied_price_ebitda = round(implied_eq_val_ebitda / implied_shares_b, 2)
    else:
        implied_price_ebitda = None

    summary = {
        "Ticker": target,
        "Company": target_row["Company"],
        "Current Price ($)": round(float(target_row["Price ($)"]), 2),
        "Implied Shares (B)": round(float(implied_shares_b), 3),
        "Peer Median EV/Rev": round(peer_medians["EV / Revenue"], 2) if pd.notna(peer_medians["EV / Revenue"]) else None,
        "Peer Median EV/EBITDA": round(peer_medians["EV / EBITDA"], 2) if pd.notna(peer_medians["EV / EBITDA"]) else None,
        "Implied Price (EV/Rev) ($)": implied_price_rev,
        "Implied Price (EV/EBITDA) ($)": implied_price_ebitda,
        "Beta": float(target_row["Beta"]),
        "Market Cap ($B)": float(target_row["Market Cap ($B)"]),
        "Total Debt ($B)": float(target_row["Total Debt ($B)"]),
        "Total Cash ($B)": float(target_row["Total Cash ($B)"]),
        "LTM Revenue ($B)": float(target_row["LTM Revenue ($B)"]),
    }

    return df, summary


def calculate_wacc(
    beta: float,
    market_cap_b: float,
    total_debt_b: float,
    rf: float = 0.042,
    erp: float = 0.050,
    pre_tax_kd: float = 0.055,
    tax_rate: float = DEFAULT_TAX_RATE,
) -> dict:
    """Compute WACC using CAPM for Cost of Equity."""
    beta_val = beta if pd.notna(beta) and beta > 0 else 1.15
    cost_of_equity = rf + beta_val * erp
    after_tax_kd = pre_tax_kd * (1 - tax_rate)

    total_cap = market_cap_b + total_debt_b
    weight_e = market_cap_b / total_cap if total_cap > 0 else 1.0
    weight_d = total_debt_b / total_cap if total_cap > 0 else 0.0

    wacc = (weight_e * cost_of_equity) + (weight_d * after_tax_kd)

    return {
        "Risk-Free Rate": rf,
        "Equity Risk Premium": erp,
        "Beta": round(beta_val, 2),
        "Cost of Equity (Ke)": round(cost_of_equity, 4),
        "After-Tax Cost of Debt (Kd)": round(after_tax_kd, 4),
        "Equity Weight": round(weight_e, 4),
        "Debt Weight": round(weight_d, 4),
        "WACC": round(wacc, 4),
    }


def extract_baseline_metrics(inc_stmt: pd.DataFrame, fallback_revenue_b: float) -> tuple[float, float, float]:
    """Extract latest FY revenue, historical YoY revenue growth, and baseline EBIT margin."""
    rev_series = None
    for key in ["Total Revenue", "Operating Revenue"]:
        if key in inc_stmt.index:
            vals = pd.to_numeric(inc_stmt.loc[key], errors="coerce").dropna()
            vals = vals[vals > 0]
            if not vals.empty:
                rev_series = vals
                break

    if rev_series is None:
        base_rev = float(fallback_revenue_b)
        hist_growth = 0.08
    else:
        base_rev = float(rev_series.iloc[0])
        if len(rev_series) >= 2 and rev_series.iloc[1] > 0:
            raw_growth = (rev_series.iloc[0] / rev_series.iloc[1]) - 1
            # Clamp extreme historical spikes/drops to realistic 5Y modeling bounds (2% to 25%)
            hist_growth = float(np.clip(raw_growth, 0.02, 0.25))
        else:
            hist_growth = 0.08

    # Extract baseline EBIT margin
    base_ebit_margin = 0.18
    if "Operating Income" in inc_stmt.index and base_rev > 0:
        ebit_vals = pd.to_numeric(inc_stmt.loc["Operating Income"], errors="coerce").dropna()
        if not ebit_vals.empty:
            raw_margin = float(ebit_vals.iloc[0]) / base_rev
            base_ebit_margin = float(np.clip(raw_margin, 0.05, 0.55))

    return base_rev, hist_growth, base_ebit_margin


def run_single_dcf(
    base_revenue_b: float,
    base_growth: float,
    base_ebit_margin: float,
    base_wacc: float,
    current_price: float,
    total_debt_b: float,
    total_cash_b: float,
    implied_shares_b: float,
    scenario_name: str = "Base",
    terminal_growth: float = DEFAULT_TERMINAL_GROWTH,
) -> tuple[pd.DataFrame, dict]:
    """Run a 5-year Unlevered DCF for a specific scenario (Bear / Base / Bull)."""
    params = SCENARIOS[scenario_name]
    adj_wacc = max(base_wacc + params["wacc_adj"], terminal_growth + 0.015)

    # Taper growth gradually over 5 years toward terminal growth
    start_growth = max(base_growth + params["revenue_growth_adj"], 0.01)
    growth_schedule = np.linspace(start_growth, max(start_growth * 0.65, terminal_growth + 0.01), PROJECTION_YEARS)

    target_margin = max(base_ebit_margin + params["margin_adj"], 0.03)
    margin_schedule = np.linspace(base_ebit_margin, target_margin, PROJECTION_YEARS)

    tax_rate = DEFAULT_TAX_RATE
    da_pct_rev = 0.06
    capex_pct_rev = 0.07
    nwc_pct_rev = 0.01

    rows = []
    rev = base_revenue_b

    for i in range(PROJECTION_YEARS):
        rev = rev * (1 + growth_schedule[i])
        ebit = rev * margin_schedule[i]
        nopat = ebit * (1 - tax_rate)
        da = rev * da_pct_rev
        capex = rev * capex_pct_rev
        delta_nwc = rev * nwc_pct_rev

        ufcf = nopat + da - capex - delta_nwc
        discount_factor = 1 / ((1 + adj_wacc) ** (i + 1))
        pv_ufcf = ufcf * discount_factor

        rows.append({
            "Period": f"Year {i + 1}",
            "Rev Growth (%)": round(float(growth_schedule[i]) * 100, 2),
            "EBIT Margin (%)": round(float(margin_schedule[i]) * 100, 2),
            "Revenue ($B)": round(rev, 2),
            "EBIT ($B)": round(ebit, 2),
            "NOPAT ($B)": round(nopat, 2),
            "D&A ($B)": round(da, 2),
            "CapEx ($B)": round(capex, 2),
            "Change in NWC ($B)": round(delta_nwc, 2),
            "UFCF ($B)": round(ufcf, 2),
            "Discount Factor": round(discount_factor, 4),
            "PV of UFCF ($B)": round(pv_ufcf, 2),
        })

    dcf_df = pd.DataFrame(rows)

    terminal_ufcf = dcf_df.iloc[-1]["UFCF ($B)"] * (1 + terminal_growth)
    terminal_value = terminal_ufcf / (adj_wacc - terminal_growth)
    pv_terminal_value = terminal_value / ((1 + adj_wacc) ** PROJECTION_YEARS)

    sum_pv_ufcf = float(dcf_df["PV of UFCF ($B)"].sum())
    implied_ev = sum_pv_ufcf + pv_terminal_value
    implied_equity_val = implied_ev - total_debt_b + total_cash_b
    implied_share_price = implied_equity_val / implied_shares_b
    upside_pct = ((implied_share_price / current_price) - 1) * 100 if current_price > 0 else 0.0

    summary = {
        "Scenario": scenario_name,
        "Applied WACC (%)": round(adj_wacc * 100, 2),
        "Terminal Growth (%)": round(terminal_growth * 100, 2),
        "Base FY Revenue ($B)": round(base_revenue_b, 2),
        "PV of 5Y UFCF ($B)": round(sum_pv_ufcf, 2),
        "Terminal Value ($B)": round(terminal_value, 2),
        "PV of Terminal Value ($B)": round(pv_terminal_value, 2),
        "Implied Enterprise Value ($B)": round(implied_ev, 2),
        "Implied Equity Value ($B)": round(implied_equity_val, 2),
        "Implied Share Price ($)": round(implied_share_price, 2),
        "Upside / Downside (%)": round(upside_pct, 2),
    }

    return dcf_df, summary


def build_sensitivity_matrix(
    base_dcf_df: pd.DataFrame,
    base_wacc: float,
    total_debt_b: float,
    total_cash_b: float,
    implied_shares_b: float,
    base_tgr: float = DEFAULT_TERMINAL_GROWTH,
) -> pd.DataFrame:
    """Generate a 5x5 Sensitivity Table of Implied Share Price (WACC vs Terminal Growth Rate)."""
    wacc_range = [base_wacc - 0.010, base_wacc - 0.005, base_wacc, base_wacc + 0.005, base_wacc + 0.010]
    tgr_range = [base_tgr - 0.010, base_tgr - 0.005, base_tgr, base_tgr + 0.005, base_tgr + 0.010]

    ufcf_list = base_dcf_df["UFCF ($B)"].tolist()
    final_ufcf = ufcf_list[-1]

    matrix_data = {}
    for tgr in tgr_range:
        col_label = f"TGR {tgr * 100:.1f}%"
        col_prices = []
        for w in wacc_range:
            if w <= tgr + 0.005:
                col_prices.append(np.nan)
                continue
            pv_ufcfs = sum(cf / ((1 + w) ** (idx + 1)) for idx, cf in enumerate(ufcf_list))
            tv = (final_ufcf * (1 + tgr)) / (w - tgr)
            pv_tv = tv / ((1 + w) ** len(ufcf_list))
            eq_val = (pv_ufcfs + pv_tv) - total_debt_b + total_cash_b
            col_prices.append(round(eq_val / implied_shares_b, 2))
        matrix_data[col_label] = col_prices

    index_labels = [f"WACC {w * 100:.2f}%" for w in wacc_range]
    return pd.DataFrame(matrix_data, index=index_labels)


def run_full_valuation(target_ticker: str, df_comps: pd.DataFrame, inc_stmt: pd.DataFrame) -> dict:
    """Orchestrate Comps, WACC, Bear/Base/Bull DCF scenarios, and Sensitivity Matrix."""
    target = target_ticker.upper().strip()
    comps_df, comps_summary = run_trading_comps(df_comps, target)

    wacc_data = calculate_wacc(
        beta=comps_summary["Beta"],
        market_cap_b=comps_summary["Market Cap ($B)"],
        total_debt_b=comps_summary["Total Debt ($B)"],
    )

    base_rev, base_growth, base_margin = extract_baseline_metrics(
        inc_stmt, fallback_revenue_b=comps_summary["LTM Revenue ($B)"]
    )

    scenarios_output = {}
    for scen in ["Bear", "Base", "Bull"]:
        dcf_df, dcf_sum = run_single_dcf(
            base_revenue_b=base_rev,
            base_growth=base_growth,
            base_ebit_margin=base_margin,
            base_wacc=wacc_data["WACC"],
            current_price=comps_summary["Current Price ($)"],
            total_debt_b=comps_summary["Total Debt ($B)"],
            total_cash_b=comps_summary["Total Cash ($B)"],
            implied_shares_b=comps_summary["Implied Shares (B)"],
            scenario_name=scen,
        )
        scenarios_output[scen] = {"df": dcf_df, "summary": dcf_sum}

    sensitivity_df = build_sensitivity_matrix(
        base_dcf_df=scenarios_output["Base"]["df"],
        base_wacc=wacc_data["WACC"],
        total_debt_b=comps_summary["Total Debt ($B)"],
        total_cash_b=comps_summary["Total Cash ($B)"],
        implied_shares_b=comps_summary["Implied Shares (B)"],
    )

    os.makedirs("data", exist_ok=True)
    comps_df.to_csv(f"data/{target}_comps_output.csv", index=False)
    scenarios_output["Base"]["df"].to_csv(f"data/{target}_dcf_base_output.csv", index=False)

    return {
        "ticker": target,
        "comps_df": comps_df,
        "comps_summary": comps_summary,
        "wacc_data": wacc_data,
        "scenarios": scenarios_output,
        "sensitivity_df": sensitivity_df,
    }


if __name__ == "__main__":
    # Standalone test using NVDA files generated in Step 2
    df_c = pd.read_csv("data/NVDA_comps_data.csv")
    df_i = pd.read_csv("data/NVDA_income_stmt.csv", index_col=0)
    res = run_full_valuation("NVDA", df_c, df_i)

    print("\n=== SCENARIO COMPARISON (NVDA) ===")
    for s_name, s_data in res["scenarios"].items():
        sm = s_data["summary"]
        print(f"{s_name:5s} | WACC: {sm['Applied WACC (%)']:5.2f}% | Implied Price: ${sm['Implied Share Price ($)']:7.2f} | Upside: {sm['Upside / Downside (%)']:+6.2f}%")

    print("\n=== SENSITIVITY MATRIX (WACC vs TGR) ===")
    print(res["sensitivity_df"])