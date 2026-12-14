import os
import yfinance as yf
import pandas as pd

# 1. Изолируем кэш yfinance внутри папки проекта
os.makedirs("data/yf_cache", exist_ok=True)
yf.set_tz_cache_location("data/yf_cache")

# 2. Список компаний: Target (INTC) + Peer Group
tickers = ["INTC", "AMD", "NVDA", "QCOM", "TXN", "MU"]
comps_rows = []

print("Загружаю рыночные данные для Peer Group...")

for symbol in tickers:
    try:
        stock = yf.Ticker(symbol)
        info = stock.info

        price = info.get("currentPrice") or info.get("regularMarketPrice") or 0
        mcap = (info.get("marketCap") or 0) / 1e9
        debt = (info.get("totalDebt") or 0) / 1e9
        cash = (info.get("totalCash") or 0) / 1e9
        rev = (info.get("totalRevenue") or 0) / 1e9
        ebitda = (info.get("ebitda") or 0) / 1e9

        comps_rows.append({
            "Ticker": symbol,
            "Company": info.get("shortName", symbol),
            "Price ($)": round(price, 2),
            "Market Cap ($B)": round(mcap, 2),
            "Total Debt ($B)": round(debt, 2),
            "Total Cash ($B)": round(cash, 2),
            "LTM Revenue ($B)": round(rev, 2),
            "LTM EBITDA ($B)": round(ebitda, 2),
            "Trailing P/E": round(info.get("trailingPE") or 0, 2),
            "Forward P/E": round(info.get("forwardPE") or 0, 2),
            "Beta": round(info.get("beta") or 0, 3),
        })
        print(f"  [OK] {symbol}")
    except Exception as e:
        print(f"  [ОШИБКА] {symbol}: {e}")

# 3. Собираем таблицу DataFrame и сохраняем в папку data/
df_comps = pd.DataFrame(comps_rows)
output_path = "data/comps_data.csv"
df_comps.to_csv(output_path, index=False)

print(f"\nТаблица успешно сохранена в {output_path}:\n")
print(df_comps.to_string(index=False))

# 4. Fetch Intel (INTC) historical financials for DCF modeling
print("\nFetching historical financials for Intel (INTC)...")
try:
    intc = yf.Ticker("INTC")

    inc_stmt = (intc.income_stmt / 1e9).round(2)
    cash_flow = (intc.cashflow / 1e9).round(2)

    inc_stmt.to_csv("data/intc_income_stmt.csv")
    cash_flow.to_csv("data/intc_cashflow.csv")

    key_inc = ["Total Revenue", "Operating Income", "Pretax Income", "Tax Provision", "Net Income"]
    key_cf = ["Operating Cash Flow", "Capital Expenditure", "Depreciation And Amortization", "Change In Working Capital"]

    print("\n--- INTC Income Statement ($B) ---")
    print(inc_stmt.loc[inc_stmt.index.isin(key_inc)])

    print("\n--- INTC Cash Flow ($B) ---")
    print(cash_flow.loc[cash_flow.index.isin(key_cf)])
except Exception as e:
    print(f"  [ERROR] Failed to fetch INTC financials: {e}")