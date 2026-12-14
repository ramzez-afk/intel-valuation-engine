from valuation import run_trading_comps, calculate_wacc, run_dcf_model
from excel_builder import build_excel_model


def main() -> None:
    print("=== Running Institutional Equity Valuation & Comps Engine (INTC) ===")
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
    build_excel_model("output/INTC_Valuation_Model.xlsx")
    print(f"Current INTC Price: ${comps_summary['Current Price ($)']:.2f}")
    print(f"Implied Price (Peer Median EV/EBITDA): ${comps_summary['Implied Price (EV/EBITDA) ($)']:.2f}")
    print(f"Implied Price (Peer Median EV/Revenue): ${comps_summary['Implied Price (EV/Rev) ($)']:.2f}")
    print(f"Implied Price (5Y DCF @ {wacc_data['WACC']*100:.2f}% WACC): ${dcf_summary['Implied DCF Share Price ($)']:.2f}")


if __name__ == "__main__":
    main()
