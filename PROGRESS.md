# Institutional Equity Valuation & Comps Engine (INTC)

## Current Status: Stage 2 Completed
- [x] Stage 1: Project workspace (`C:\Projects\intel-valuation-engine`), isolated `venv`, and dependencies (`yfinance`, `pandas`, `openpyxl`)
- [x] Stage 2: Built `fetcher.py` with isolated cache (`data/yf_cache`) and error handling; pulled live Peer Group Comps (`INTC`, `AMD`, `NVDA`, `QCOM`, `TXN`, `MU`) and INTC historical financials to `data/`

## Next Step
- [ ] Stage 3: Financial math engine — Trading Comps multiples (`EV/EBITDA`, `EV/Revenue`, `P/E`), `WACC` calculation via CAPM, and 5-year Unlevered FCF (`DCF`) model