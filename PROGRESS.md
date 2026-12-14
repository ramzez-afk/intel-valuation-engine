# Institutional Equity Valuation & Comps Engine (INTC)

## Current Status: v1.0 Completed & Deployed
- [x] Stage 1: Project workspace, isolated `venv`, and dependencies (`yfinance`, `pandas`, `numpy`, `openpyxl`)
- [x] Stage 2: Built `fetcher.py` with isolated cache (`data/yf_cache`) and error handling; pulled live Peer Group Comps (`INTC`, `AMD`, `NVDA`, `QCOM`, `TXN`, `MU`) and INTC historical financials to `data/`
- [x] Stage 3: Built `valuation.py` — Trading Comps (`EV/EBITDA`, `EV/Revenue`), CAPM-based WACC, and 5-year Unlevered DCF engine
- [x] Stage 4: Built `excel_builder.py` & `main.py` — automated Wall Street-formatted workbook (`output/INTC_Valuation_Model.xlsx`) with dynamic Excel formulas and 2D WACC/Terminal Growth sensitivity analysis

## Next Step (v2.0 Roadmap)
- [ ] CLI interactive ticker & peer group input + Bear / Base / Bull scenario modeling
