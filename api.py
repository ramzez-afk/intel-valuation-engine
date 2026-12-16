# api.py
import os
import re
import time
import tempfile
from collections import defaultdict
from fastapi import FastAPI, HTTPException, Query, Request, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
import pandas as pd
import numpy as np

from config import DEFAULT_PEERS
from fetcher import fetch_comps_data, fetch_historical_financials
from valuation import run_full_valuation
from excel_builder import build_excel_model

app = FastAPI(
    title="Institutional Equity Valuation & Comps API",
    description="Wall Street-grade Trading Comps, CAPM WACC, and 3-Scenario DCF Valuation Engine.",
    version="3.0.0",
)

# 1. CORS Security: allow only trusted frontend origins
raw_origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
allowed_origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)

# 2. Input Validation & Security Helpers
TICKER_PATTERN = re.compile(r"^[A-Z0-9.-]{1,10}$")
CACHE_TTL_SECONDS = 12 * 3600  # 12 hours
RATE_LIMIT_MAX_REQUESTS = 15
RATE_LIMIT_WINDOW_SECONDS = 60

_valuation_cache: dict[str, tuple[float, dict]] = {}
_rate_limit_store: dict[str, list[float]] = defaultdict(list)


def validate_ticker(ticker: str) -> str:
    clean = ticker.strip().upper()
    if not TICKER_PATTERN.match(clean):
        raise HTTPException(
            status_code=400,
            detail=f"Invalid ticker format '{ticker}'. Use 1-10 uppercase alphanumeric characters.",
        )
    return clean


def parse_and_validate_peers(target: str, peers_param: str | None) -> list[str]:
    if peers_param:
        raw_list = [p.strip().upper() for p in peers_param.split(",") if p.strip()]
        validated = []
        for p in raw_list:
            clean_p = validate_ticker(p)
            if clean_p != target and clean_p not in validated:
                validated.append(clean_p)
        if not validated:
            raise HTTPException(status_code=400, detail="Provide at least one valid peer ticker different from target.")
        if len(validated) > 8:
            raise HTTPException(status_code=400, detail="Maximum 8 peer tickers allowed per request.")
        return validated

    if target in DEFAULT_PEERS:
        return DEFAULT_PEERS[target]

    raise HTTPException(
        status_code=400,
        detail=f"No default peers mapped for '{target}'. Pass ?peers=TICKER1,TICKER2 in query parameters.",
    )


def enforce_rate_limit(request: Request) -> None:
    client_ip = request.client.host if request.client else "unknown"
    now = time.time()
    recent = [ts for ts in _rate_limit_store[client_ip] if now - ts < RATE_LIMIT_WINDOW_SECONDS]
    if len(recent) >= RATE_LIMIT_MAX_REQUESTS:
        raise HTTPException(status_code=429, detail="Rate limit exceeded. Try again in 1 minute.")
    recent.append(now)
    _rate_limit_store[client_ip] = recent


def sanitize_for_json(obj):
    """Convert DataFrames, numpy scalars, and NaN/Inf values into clean JSON-safe Python types."""
    if isinstance(obj, pd.DataFrame):
        clean_df = obj.replace([np.inf, -np.inf], np.nan)
        return clean_df.where(pd.notna(clean_df), None).to_dict(orient="records")
    if isinstance(obj, dict):
        return {str(k): sanitize_for_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize_for_json(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        return None if (np.isnan(obj) or np.isinf(obj)) else float(obj)
    return obj


def get_or_compute_valuation(target: str, peers: list[str]) -> dict:
    cache_key = f"{target}:{','.join(sorted(peers))}"
    now = time.time()

    if cache_key in _valuation_cache:
        cached_ts, cached_data = _valuation_cache[cache_key]
        if now - cached_ts < CACHE_TTL_SECONDS:
            return cached_data

    try:
        df_comps = fetch_comps_data(target, peers)
        financials = fetch_historical_financials(target)
        results = run_full_valuation(
            target_ticker=target,
            df_comps=df_comps,
            inc_stmt=financials["income_stmt"],
            cash_flow=financials["cash_flow"],
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        print(f"[API ERROR] {target}: {e}")
        raise HTTPException(
            status_code=502,
            detail=f"Failed to fetch or compute valuation data for '{target}'. Verify ticker and try again.",
        )

    _valuation_cache[cache_key] = (now, results)
    return results


def _cleanup_temp_file(path: str) -> None:
    try:
        if os.path.exists(path):
            os.remove(path)
    except OSError:
        pass


# =========================================================================
# API ENDPOINTS
# =========================================================================

@app.get("/api/health")
def health_check():
    return {"status": "ok", "service": "equity-valuation-engine", "version": "3.0.0"}


@app.get("/api/valuation/{ticker}")
def get_valuation(
    ticker: str,
    request: Request,
    peers: str | None = Query(default=None, description="Comma-separated peer tickers, e.g. MSFT,GOOGL,NVDA"),
):
    enforce_rate_limit(request)
    clean_target = validate_ticker(ticker)
    peer_list = parse_and_validate_peers(clean_target, peers)

    raw_results = get_or_compute_valuation(clean_target, peer_list)

    sens_df = raw_results["sensitivity_df"].copy()
    sens_df.insert(0, "WACC", sens_df.index)

    payload = {
        "ticker": raw_results["ticker"],
        "peers": peer_list,
        "comps_table": raw_results["comps_df"],
        "comps_summary": raw_results["comps_summary"],
        "wacc": raw_results["wacc_data"],
        "drivers": raw_results["drivers"],
        "scenarios": {
            scen: {
                "projection": raw_results["scenarios"][scen]["df"],
                "summary": raw_results["scenarios"][scen]["summary"],
            }
            for scen in ["Bear", "Base", "Bull"]
        },
        "sensitivity_matrix": sens_df,
    }
    return sanitize_for_json(payload)


@app.get("/api/export/{ticker}")
def export_excel(
    ticker: str,
    request: Request,
    background_tasks: BackgroundTasks,
    peers: str | None = Query(default=None, description="Comma-separated peer tickers"),
):
    enforce_rate_limit(request)
    clean_target = validate_ticker(ticker)
    peer_list = parse_and_validate_peers(clean_target, peers)

    raw_results = get_or_compute_valuation(clean_target, peer_list)

    fd, tmp_path = tempfile.mkstemp(prefix=f"{clean_target}_", suffix=".xlsx")
    os.close(fd)

    build_excel_model(raw_results, output_path=tmp_path)
    background_tasks.add_task(_cleanup_temp_file, tmp_path)

    return FileResponse(
        path=tmp_path,
        filename=f"{clean_target}_Valuation_Model.xlsx",
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )