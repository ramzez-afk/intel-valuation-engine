# fetcher.py
import os
import yfinance as yf
import pandas as pd
from config import DEFAULT_PEERS

# Isolate yfinance timezone cache inside the project directory
os.makedirs("data/yf_cache", exist_ok=True)
yf.set_tz_cache_location("data/yf_cache")

SECTOR_PEER_BENCHMARKS = {
    "Technology": ["AAPL", "MSFT", "NVDA", "ORCL", "CRM", "ADBE"],
    "Communication Services": ["GOOGL", "META", "NFLX", "DIS", "TMUS", "VZ"],
    "Financial Services": ["JPM", "BAC", "GS", "MS", "V", "MA"],
    "Healthcare": ["LLY", "UNH", "JNJ", "ABBV", "MRK", "TMO"],
    "Consumer Cyclical": ["AMZN", "TSLA", "HD", "MCD", "NKE", "LOW"],
    "Consumer Defensive": ["WMT", "PG", "COST", "KO", "PEP", "PM"],
    "Energy": ["XOM", "CVX", "COP", "SLB", "EOG", "MPC"],
    "Industrials": ["CAT", "GE", "HON", "UNP", "UPS", "BA"],
    "Basic Materials": ["LIN", "APD", "SHW", "FCX", "NEM", "ECL"],
    "Real Estate": ["PLD", "AMT", "EQIX", "SPG", "O", "PSA"],
    "Utilities": ["NEE", "SO", "DUK", "CEG", "AEP", "SRE"],
}

FALLBACK_MARKET_PEERS = ["AAPL", "MSFT", "GOOGL", "AMZN", "JPM", "XOM"]


def resolve_auto_peers(target_ticker: str) -> list[str]:
    """Automatically resolve a sector-matched peer group via yfinance when no defaults exist."""
    target = target_ticker.upper().strip()
    if target in DEFAULT_PEERS:
        return DEFAULT_PEERS[target]

    try:
        info = yf.Ticker(target).info
        sector = info.get("sector")
        if sector and sector in SECTOR_PEER_BENCHMARKS:
            peers = [p for p in SECTOR_PEER_BENCHMARKS[sector] if p != target][:5]
            if peers:
                return peers
    except Exception as e:
        print(f"  [WARN] Sector lookup failed for {target}: {e}")

    return [p for p in FALLBACK_MARKET_PEERS if p != target][:5]


def get_peers_for_ticker(target_ticker: str, custom_peers: list[str] | None = None) -> list[str]:
    """Resolve the peer group for a target ticker using custom inputs, defaults, or sector auto-matching."""
    target = target_ticker.upper().strip()
    if custom_peers:
        peers = [p.upper().strip() for p in custom_peers if p.upper().strip() != target]
        return peers
    return resolve_auto_peers(target)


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