# config.py

# Default peer groups (Comps) mapped by sector leaders.
# If a user enters a ticker not listed here, the CLI/API will prompt for custom peers.
DEFAULT_PEERS = {
    "INTC": ["AMD", "NVDA", "QCOM", "TXN", "MU"],
    "NVDA": ["AMD", "INTC", "AVGO", "QCOM", "MRVL"],
    "AAPL": ["MSFT", "GOOGL", "META", "AMZN", "SONY"],
    "MSFT": ["AAPL", "GOOGL", "AMZN", "ORCL", "CRM"],
    "GOOGL": ["MSFT", "META", "AMZN", "AAPL", "ORCL"],
    "AMZN": ["MSFT", "GOOGL", "WMT", "BABA", "CRM"],
    "TSLA": ["TM", "F", "GM", "RIVN", "BYDDY"],
}

# DCF Scenario Modeling parameters (Bear / Base / Bull)
# revenue_growth_adj: delta applied to baseline revenue growth rate
# margin_adj: delta applied to operating/FCF margin
# wacc_adj: delta applied to discount rate (WACC)
SCENARIOS = {
    "Bear": {
        "revenue_growth_adj": -0.03,  # -3.0% revenue growth stress
        "margin_adj": -0.02,          # -2.0% margin compression
        "wacc_adj": 0.015,            # +1.5% higher risk premium
    },
    "Base": {
        "revenue_growth_adj": 0.0,
        "margin_adj": 0.0,
        "wacc_adj": 0.0,
    },
    "Bull": {
        "revenue_growth_adj": 0.03,   # +3.0% upside growth
        "margin_adj": 0.02,           # +2.0% margin expansion
        "wacc_adj": -0.01,            # -1.0% lower cost of capital
    },
}

# Default fallback assumptions if yfinance data is incomplete
DEFAULT_TAX_RATE = 0.21
DEFAULT_TERMINAL_GROWTH = 0.025
PROJECTION_YEARS = 5