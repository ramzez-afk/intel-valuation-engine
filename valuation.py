import pandas as pd
import numpy as np


def run_trading_comps(comps_path: str) -> tuple[pd.DataFrame, dict]:
    """Calculate Enterprise Value, trading multiples, and implied INTC valuation."""
    df = pd.read_csv(comps_path)

    df["EV ($B)"] = df["Market Cap ($B)"] + df["Total Debt ($B)"] - df["Total Cash ($B)"]
    df["EV / Revenue"] = np.where(
        df["LTM Revenue ($B)"] > 0, df["EV ($B)"] / df["LTM Revenue ($B)"], np.nan
    )
    df["EV / EBITDA"] = np.where(
        df["LTM EBITDA ($B)"] > 0, df["EV ($B)"] / df["LTM EBITDA ($B)"], np.nan
    )

    intc = df[df["Ticker"] == "INTC"].iloc[0]
    peers = df[df["Ticker"] != "INTC"]

    peer_medians = {
        "EV / Revenue": peers["EV / Revenue"].median(),
        "EV / EBITDA": peers["EV / EBITDA"].median(),
        "Trailing P/E": pd.to_numeric(peers["Trailing P/E"], errors="coerce").median(),
        "Forward P/E": pd.to_numeric(peers["Forward P/E"], errors="coerce").median(),
    }

    implied_shares_b = intc["Market Cap ($B)"] / intc["Price ($)"]
    implied_ev_rev = intc["LTM Revenue ($B)"] * peer_medians["EV / Revenue"]
    implied_eq_val_rev = implied_ev_rev - intc["Total Debt ($B)"] + intc["Total Cash ($B)"]
    implied_price_rev = implied_eq_val_rev / implied_shares_b

    if intc["LTM EBITDA ($B)"] > 0:
        implied_ev_ebitda = intc["LTM EBITDA ($B)"] * peer_medians["EV / EBITDA"]
        implied_eq_val_ebitda = (
            implied_ev_ebitda - intc["Total Debt ($B)"] + intc["Total Cash ($B)"]
        )
        implied_price_ebitda = implied_eq_val_ebitda / implied_shares_b
    else:
        implied_price_ebitda = np.nan

    summary = {
        "Current Price ($)": round(intc["Price ($)"], 2),
        "Implied Shares (B)": round(implied_shares_b, 3),
        "Peer Median EV/Rev": round(peer_medians["EV / Revenue"], 2),
        "Peer Median EV/EBITDA": round(peer_medians["EV / EBITDA"], 2),
        "Implied Price (EV/Rev) ($)": round(implied_price_rev, 2),
        "Implied Price (EV/EBITDA) ($)": (
            round(implied_price_ebitda, 2) if not np.isnan(implied_price_ebitda) else "N/A (Neg EBITDA)"
        ),
        "Beta": intc["Beta"],
        "Market Cap ($B)": intc["Market Cap ($B)"],
        "Total Debt ($B)": intc["Total Debt ($B)"],
        "Total Cash ($B)": intc["Total Cash ($B)"],
        "LTM Revenue ($B)": intc["LTM Revenue ($B)"],
    }

    return df, summary


def calculate_wacc(
    beta: float,
    market_cap_b: float,
    total_debt_b: float,
    rf: float = 0.042,
    erp: float = 0.050,
    pre_tax_kd: float = 0.055,
    tax_rate: float = 0.21,
) -> dict:
    """Compute WACC using CAPM for Cost of Equity."""
    beta_val = beta if pd.notna(beta) and beta > 0 else 1.15
    cost_of_equity = rf + beta_val * erp
    after_tax_kd = pre_tax_kd * (1 - tax_rate)

    total_cap = market_cap_b + total_debt_b
    weight_e = market_cap_b / total_cap
    weight_d = total_debt_b / total_cap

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


def run_dcf_model(
    income_stmt_path: str,
    wacc: float,
    total_debt_b: float,
    total_cash_b: float,
    implied_shares_b: float,
    fallback_revenue_b: float | None = None,
    terminal_growth: float = 0.025,
) -> tuple[pd.DataFrame, dict]:
    """Build a 5-year Unlevered DCF model for INTC."""
    inc = pd.read_csv(income_stmt_path, index_col=0)

    revenue_keys = ["Total Revenue", "Operating Revenue"]
    base_revenue_b = None

    for key in revenue_keys:
        if key in inc.index:
            valid_vals = pd.to_numeric(inc.loc[key], errors="coerce").dropna()
            positive_vals = valid_vals[valid_vals > 0]
            if not positive_vals.empty:
                base_revenue_b = float(positive_vals.iloc[0]) 
                break

    if base_revenue_b is None:
        if fallback_revenue_b is not None and fallback_revenue_b > 0:
            base_revenue_b = float(fallback_revenue_b)
        else:
            raise KeyError("No positive revenue figure found in income statement or fallback.")

    years = ["Year 1", "Year 2", "Year 3", "Year 4", "Year 5"]
    rev_growth = [0.06, 0.08, 0.09, 0.08, 0.06]
    ebit_margin = [0.08, 0.12, 0.16, 0.19, 0.21]
    tax_rate = 0.21
    da_pct_rev = 0.18
    capex_pct_rev = 0.22
    nwc_pct_rev = 0.01

    rows = []
    rev = base_revenue_b

    for i, yr in enumerate(years):
        rev = rev * (1 + rev_growth[i])
        ebit = rev * ebit_margin[i]
        nopat = ebit * (1 - tax_rate)
        da = rev * da_pct_rev
        capex = rev * capex_pct_rev
        delta_nwc = rev * nwc_pct_rev

        ufcf = nopat + da - capex - delta_nwc
        discount_factor = 1 / ((1 + wacc) ** (i + 1))
        pv_ufcf = ufcf * discount_factor

        rows.append(
            {
                "Period": yr,
                "Revenue ($B)": round(rev, 2),
                "EBIT ($B)": round(ebit, 2),
                "NOPAT ($B)": round(nopat, 2),
                "D&A ($B)": round(da, 2),
                "CapEx ($B)": round(capex, 2),
                "Change in NWC ($B)": round(delta_nwc, 2),
                "UFCF ($B)": round(ufcf, 2),
                "Discount Factor": round(discount_factor, 4),
                "PV of UFCF ($B)": round(pv_ufcf, 2),
            }
        )

    dcf_df = pd.DataFrame(rows)

    terminal_ufcf = dcf_df.iloc[-1]["UFCF ($B)"] * (1 + terminal_growth)
    terminal_value = terminal_ufcf / (wacc - terminal_growth)
    pv_terminal_value = terminal_value / ((1 + wacc) ** 5)

    sum_pv_ufcf = dcf_df["PV of UFCF ($B)"].sum()
    implied_ev = sum_pv_ufcf + pv_terminal_value
    implied_equity_val = implied_ev - total_debt_b + total_cash_b
    implied_share_price = implied_equity_val / implied_shares_b

    dcf_summary = {
        "Base FY Revenue ($B)": round(base_revenue_b, 2),
        "PV of 5Y UFCF ($B)": round(sum_pv_ufcf, 2),
        "Terminal Value ($B)": round(terminal_value, 2),
        "PV of Terminal Value ($B)": round(pv_terminal_value, 2),
        "Implied Enterprise Value ($B)": round(implied_ev, 2),
        "Implied Equity Value ($B)": round(implied_equity_val, 2),
        "Implied DCF Share Price ($)": round(implied_share_price, 2),
    }

    return dcf_df, dcf_summary


if __name__ == "__main__":
    comps_df, comps_summary = run_trading_comps("data/comps_data.csv")
    wacc_data = calculate_wacc(
        beta=comps_summary["Beta"],
        market_cap_b=comps_summary["Market Cap ($B)"],
        total_debt_b=comps_summary["Total Debt ($B)"],
    )
    dcf_df, dcf_summary = run_dcf_model(
        income_stmt_path="data/intc_income_stmt.csv",
        wacc=wacc_data["WACC"],
        total_debt_b=comps_summary["Total Debt ($B)"],
        total_cash_b=comps_summary["Total Cash ($B)"],
        implied_shares_b=comps_summary["Implied Shares (B)"],
        fallback_revenue_b=comps_summary["LTM Revenue ($B)"],
    )

    comps_df.to_csv("data/comps_output.csv", index=False)
    dcf_df.to_csv("data/dcf_output.csv", index=False)

    print("\n=== 1. TRADING COMPS TABLE ===")
    print(comps_df[["Ticker", "Price ($)", "EV ($B)", "EV / Revenue", "EV / EBITDA"]].to_string(index=False))

    print("\n=== 2. COMPS IMPLIED VALUATION (INTC) ===")
    for k, v in comps_summary.items():
        print(f"{k}: {v}")

    print("\n=== 3. WACC & CAPM BREAKDOWN ===")
    for k, v in wacc_data.items():
        print(f"{k}: {v}")

    print("\n=== 4. 5-YEAR DCF PROJECTION ===")
    print(dcf_df.to_string(index=False))

    print("\n=== 5. DCF IMPLIED VALUATION (INTC) ===")
    for k, v in dcf_summary.items():
        print(f"{k}: {v}")
