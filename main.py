# main.py
import sys
from config import DEFAULT_PEERS
from fetcher import get_peers_for_ticker, fetch_comps_data, fetch_historical_financials
from valuation import run_full_valuation
from excel_builder import build_excel_model


def run_valuation_pipeline(target_ticker: str, custom_peers: list[str] | None = None) -> dict:
    """End-to-end valuation pipeline: Fetch -> Value (Comps + 3-Scenario DCF) -> Build Excel."""
    target = target_ticker.upper().strip()
    peers = get_peers_for_ticker(target, custom_peers)

    if not peers:
        raise ValueError(f"No peer group provided or configured for '{target}'.")

    # 1. Fetch live market & financial statement data
    df_comps = fetch_comps_data(target, peers)
    financials = fetch_historical_financials(target)

    # 2. Run Comps, WACC, Bear/Base/Bull DCF, and Sensitivity Matrix
    # 2. Run Comps, WACC, Bear/Base/Bull DCF, and Sensitivity Matrix
    results = run_full_valuation(
        target_ticker=target,
        df_comps=df_comps,
        inc_stmt=financials["income_stmt"],
        cash_flow=financials["cash_flow"],
    )

    # 3. Export 5-tab institutional Excel workbook
    excel_path = build_excel_model(results)
    results["excel_path"] = excel_path
    return results


def print_terminal_report(results: dict) -> None:
    """Render a clean institutional summary in the terminal."""
    cs = results["comps_summary"]
    wacc = results["wacc_data"]
    scens = results["scenarios"]
    target = results["ticker"]

    print("\n" + "=" * 68)
    print(f"  INSTITUTIONAL VALUATION REPORT: {cs['Company'].upper()} ({target})")
    print("=" * 68)
    print(f"  Current Share Price:             ${cs['Current Price ($)']:,.2f}")
    print(f"  Market Cap / Enterprise Value:   ${cs['Market Cap ($B)']:,.2f}B / ${(cs['Market Cap ($B)'] + cs['Total Debt ($B)'] - cs['Total Cash ($B)']):,.2f}B")
    print(f"  Calculated Base WACC:            {wacc['WACC'] * 100:.2f}% (Beta: {wacc['Beta']:.2f})")
    print("-" * 68)

    ebitda_p = f"${cs['Implied Price (EV/EBITDA) ($)']:.2f}" if cs["Implied Price (EV/EBITDA) ($)"] else "N/A"
    rev_p = f"${cs['Implied Price (EV/Rev) ($)']:.2f}" if cs["Implied Price (EV/Rev) ($)"] else "N/A"
    print(f"  Trading Comps (Peer EV/EBITDA):  {ebitda_p}")
    print(f"  Trading Comps (Peer EV/Revenue): {rev_p}")
    print("-" * 68)
    print("  5-YEAR UNLEVERED DCF SCENARIOS:")
    for s_name in ["Bear", "Base", "Bull"]:
        sm = scens[s_name]["summary"]
        print(
            f"    {s_name:5s} | WACC: {sm['Applied WACC (%)']:5.2f}% | "
            f"Fair Value: ${sm['Implied Share Price ($)']:7.2f} | "
            f"Upside: {sm['Upside / Downside (%)']:+6.2f}%"
        )
    print("-" * 68)
    print(f"  [SAVED] Excel Model -> {results['excel_path']}")
    print("=" * 68 + "\n")


def interactive_cli() -> None:
    """Interactive Command-Line Interface for running valuations on any public ticker."""
    print("\n=== Institutional Equity Valuation & Comps Engine v2.0 ===")
    raw_ticker = input("Enter target ticker (default: INTC): ").strip().upper()
    target = raw_ticker if raw_ticker else "INTC"

    default_list = DEFAULT_PEERS.get(target, [])
    if default_list:
        print(f"Default peers for {target}: {', '.join(default_list)}")
        raw_peers = input("Press Enter to use defaults, or type custom peers (comma-separated): ").strip()
        custom_peers = [p.strip() for p in raw_peers.split(",") if p.strip()] if raw_peers else None
    else:
        raw_peers = input(f"No default peers for {target}. Enter peer tickers (comma-separated, e.g. AAPL,MSFT,GOOGL): ").strip()
        custom_peers = [p.strip() for p in raw_peers.split(",") if p.strip()]

    try:
        results = run_valuation_pipeline(target, custom_peers)
        print_terminal_report(results)
    except PermissionError:
        print(f"\n[ERROR] Permission denied: Close 'output/{target}_Valuation_Model.xlsx' in Excel and run again.")
        sys.exit(1)
    except Exception as e:
        print(f"\n[ERROR] Pipeline failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    interactive_cli()