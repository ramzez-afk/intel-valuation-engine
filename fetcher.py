# fetcher.py
import os
import yfinance as yf
import pandas as pd
from config import DEFAULT_PEERS

# Isolate yfinance timezone cache inside the project directory
os.makedirs("data/yf_cache", exist_ok=True)
yf.set_tz_cache_location("data/yf_cache")


def get_peers_for_ticker(target_ticker: str, custom_peers: list[str] | None = None) -> list[str]:
    """Resolve the peer group for a target ticker using custom inputs or config defaults."""
    target = target_ticker.upper().strip()
    if custom_peers:
        # Clean, uppercase, and ensure target is not duplicated inside peers
        peers = [p.upper().strip() for p in custom_peers if p.upper().strip() != target]
        return peers
    return DEFAULT_PEERS.get(target, [])


def fetch_comps_data(target_ticker: str, peers: list[str]) -> pd.DataFrame:
    """Fetch current market metrics and trading multiples for the target and its peer group."""
    target = target_ticker.upper().strip()
    all_tickers = [target] + [p for p in peers if p != target]
    comps_rows = []

    print(f"[INFO] Fetching market & comps data for: {', '.join(all_tickers)}...")

    for symbol in all_tickers:
        try:
            stock = yf.Ticker(symbol)
            info = stock.info

            price = info.get("currentPrice") or info.get("regularMarketPrice") or 0.0
            if price == 0.0:
                print(f"  [WARN] No valid price found for {symbol}. Skipping.")
                continue

            mcap = (info.get("marketCap") or 0) / 1e9
            debt = (info.get("totalDebt") or 0) / 1e9
            cash = (info.get("totalCash") or 0) / 1e9
            rev = (info.get("totalRevenue") or 0) / 1e9
            ebitda = (info.get("ebitda") or 0) / 1e9

            comps_rows.append({
                "Ticker": symbol,
                "Company": info.get("shortName", symbol),
                "Is_Target": symbol == target,
                "Price ($)": round(price, 2),
                "Market Cap ($B)": round(mcap, 2),
                "Total Debt ($B)": round(debt, 2),
                "Total Cash ($B)": round(cash, 2),
                "LTM Revenue ($B)": round(rev, 2),
                "LTM EBITDA ($B)": round(ebitda, 2),
                "Trailing P/E": round(info.get("trailingPE") or 0, 2),
                "Forward P/E": round(info.get("forwardPE") or 0, 2),
                "Beta": round(info.get("beta") or 1.0, 3),
            })
            print(f"  [OK] {symbol}")
        except Exception as e:
            print(f"  [ERROR] Failed to fetch {symbol}: {e}")

    df_comps = pd.DataFrame(comps_rows)
    os.makedirs("data", exist_ok=True)
    output_path = f"data/{target}_comps_data.csv"
    df_comps.to_csv(output_path, index=False)
    print(f"[INFO] Comps data saved to {output_path}")
    return df_comps


def fetch_historical_financials(target_ticker: str) -> dict:
    """Fetch historical Income Statement and Cash Flow Statement ($B) for DCF modeling."""
    target = target_ticker.upper().strip()
    print(f"[INFO] Fetching historical financial statements for {target}...")

    try:
        stock = yf.Ticker(target)
        inc_stmt = (stock.income_stmt / 1e9).round(2)
        cash_flow = (stock.cashflow / 1e9).round(2)

        if inc_stmt.empty or cash_flow.empty:
            raise ValueError(f"Empty financial statements returned for {target}")

        # Standardize 'Total Revenue' fallback if yfinance uses 'Operating Revenue'
        if "Total Revenue" not in inc_stmt.index and "Operating Revenue" in inc_stmt.index:
            inc_stmt.loc["Total Revenue"] = inc_stmt.loc["Operating Revenue"]

        os.makedirs("data", exist_ok=True)
        inc_stmt.to_csv(f"data/{target}_income_stmt.csv")
        cash_flow.to_csv(f"data/{target}_cashflow.csv")

        return {
            "ticker": target,
            "income_stmt": inc_stmt,
            "cash_flow": cash_flow,
        }
    except Exception as e:
        print(f"  [ERROR] Failed to fetch {target} financials: {e}")
        raise


if __name__ == "__main__":
    # Quick standalone test with NVDA to verify dynamic behavior
    test_ticker = "NVDA"
    peers = get_peers_for_ticker(test_ticker)
    df = fetch_comps_data(test_ticker, peers)
    print("\n", df.to_string(index=False))
    fin = fetch_historical_financials(test_ticker)
    print(f"\n[OK] Loaded {fin['ticker']} historicals successfully.")