"use client";

import React, { useState, useEffect, useCallback } from "react";
import {
  Search,
  Download,
  TrendingUp,
  TrendingDown,
  Activity,
  Layers,
  ShieldAlert,
  RefreshCw,
  Building2,
  Percent,
  DollarSign,
} from "lucide-react";

interface CompsRow {
  Ticker: string;
  Company: string;
  Is_Target: boolean;
  "Price ($)": number;
  "Market Cap ($B)": number;
  "Total Debt ($B)": number;
  "Total Cash ($B)": number;
  "LTM Revenue ($B)": number;
  "LTM EBITDA ($B)": number;
  "Trailing P/E": number;
  "Forward P/E": number;
  Beta: number;
  "EV ($B)"?: number;
  "EV / Revenue"?: number | null;
  "EV / EBITDA"?: number | null;
}

interface ScenarioSummary {
  Scenario: string;
  "Applied WACC (%)": number;
  "Terminal Growth (%)": number;
  "PV of 5Y UFCF ($B)": number;
  "PV of Terminal Value ($B)": number;
  "Implied Enterprise Value ($B)": number;
  "Implied Equity Value ($B)": number;
  "Implied Share Price ($)": number;
  "Upside / Downside (%)": number;
}

interface ValuationResponse {
  ticker: string;
  peers: string[];
  comps_table: CompsRow[];
  comps_summary: {
    Ticker: string;
    Company: string;
    "Current Price ($)": number;
    "Market Cap ($B)": number;
    "Total Debt ($B)": number;
    "Total Cash ($B)": number;
    "Peer Median EV/EBITDA": number | null;
    "Peer Median EV/Rev": number | null;
    "Implied Price (EV/EBITDA) ($)": number | null;
    "Implied Price (EV/Rev) ($)": number | null;
  };
  wacc: {
    Beta: number;
    "Cost of Equity (Ke)": number;
    "After-Tax Cost of Debt (Kd)": number;
    "Equity Weight": number;
    "Debt Weight": number;
    WACC: number;
  };
  drivers: {
    base_revenue_b: number;
    hist_growth: number;
    base_ebit_margin: number;
    capex_pct_rev: number;
    da_pct_rev: number;
  };
  scenarios: {
    Bear: { projection: Record<string, number | string>[]; summary: ScenarioSummary };
    Base: { projection: Record<string, number | string>[]; summary: ScenarioSummary };
    Bull: { projection: Record<string, number | string>[]; summary: ScenarioSummary };
  };
  sensitivity_matrix: Record<string, number | string>[];
}

const QUICK_TICKERS = ["NVDA", "INTC", "AAPL", "MSFT", "GOOGL", "AMZN"];

export default function ValuationDashboard() {
  const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

  const [tickerInput, setTickerInput] = useState("NVDA");
  const [peersInput, setPeersInput] = useState("");
  const [activeScenario, setActiveScenario] = useState<"Bear" | "Base" | "Bull">("Base");

  const [data, setData] = useState<ValuationResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [downloading, setDownloading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const fetchValuation = useCallback(
    async (targetTicker: string, customPeers?: string) => {
      const cleanTicker = targetTicker.trim().toUpperCase();
      if (!cleanTicker) return;

      setLoading(true);
      setError(null);

      try {
        const params = new URLSearchParams();
        if (customPeers && customPeers.trim()) {
          params.set("peers", customPeers.trim().toUpperCase());
        }
        const queryStr = params.toString() ? `?${params.toString()}` : "";
        const res = await fetch(`${apiUrl}/api/valuation/${encodeURIComponent(cleanTicker)}${queryStr}`);

        if (!res.ok) {
          const errBody = await res.json().catch(() => ({}));
          throw new Error(errBody.detail || `Server responded with status ${res.status}`);
        }

        const json: ValuationResponse = await res.json();
        setData(json);
        setActiveScenario("Base");
      } catch (err: unknown) {
        setError(err instanceof Error ? err.message : "Failed to connect to valuation backend.");
      } finally {
        setLoading(false);
      }
    },
    [apiUrl]
  );

  useEffect(() => {
    fetchValuation("NVDA");
  }, [fetchValuation]);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    fetchValuation(tickerInput, peersInput);
  };

  const handleQuickSelect = (symbol: string) => {
    setTickerInput(symbol);
    setPeersInput("");
    fetchValuation(symbol, "");
  };

  const handleExportExcel = async () => {
    if (!data) return;
    setDownloading(true);
    try {
      const params = new URLSearchParams();
      if (peersInput.trim()) {
        params.set("peers", peersInput.trim().toUpperCase());
      }
      const queryStr = params.toString() ? `?${params.toString()}` : "";
      const res = await fetch(`${apiUrl}/api/export/${encodeURIComponent(data.ticker)}${queryStr}`);
      if (!res.ok) throw new Error("Failed to generate Excel workbook.");

      const blob = await res.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${data.ticker}_Valuation_Model.xlsx`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Excel download failed.");
    } finally {
      setDownloading(false);
    }
  };

  const fmtNum = (val: number | null | undefined, digits = 2, prefix = "", suffix = "") => {
    if (val === null || val === undefined || Number.isNaN(val)) return "N/A";
    return `${prefix}${val.toLocaleString("en-US", {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    })}${suffix}`;
  };

  const currentScenarioData = data ? data.scenarios[activeScenario] : null;
  const currentPrice = data?.comps_summary["Current Price ($)"] ?? 0;

  return (
    <div className="min-h-screen bg-[#090d16] text-slate-100 font-sans selection:bg-emerald-500/30">
      {/* Top Institutional Header */}
      <header className="border-b border-slate-800/80 bg-[#0d1320]/90 backdrop-blur-md sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="h-10 w-10 rounded-lg bg-emerald-500/10 border border-emerald-500/30 flex items-center justify-center text-emerald-400">
              <Activity className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-lg font-bold tracking-tight text-white">
                  INSTITUTIONAL EQUITY VALUATION ENGINE
                </h1>
                <span className="text-[11px] font-mono uppercase px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                  v3.0 Live
                </span>
              </div>
              <p className="text-xs text-slate-400">
                CAPM WACC • 5-Year Unlevered DCF • Trading Comps • Sensitivity Matrix
              </p>
            </div>
          </div>

          {/* Search & Peer Controls */}
          <form onSubmit={handleSearch} className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={tickerInput}
                onChange={(e) => setTickerInput(e.target.value.toUpperCase())}
                placeholder="Ticker (e.g. NVDA)"
                maxLength={10}
                className="w-32 sm:w-36 pl-9 pr-3 py-2 bg-[#131b2e] border border-slate-700 rounded-lg text-sm font-mono uppercase text-white placeholder-slate-500 focus:outline-none focus:border-emerald-500"
              />
            </div>

            <input
              type="text"
              value={peersInput}
              onChange={(e) => setPeersInput(e.target.value.toUpperCase())}
              placeholder="Custom peers (optional: AMD,INTC)"
              className="w-48 sm:w-60 px-3 py-2 bg-[#131b2e] border border-slate-700 rounded-lg text-sm font-mono uppercase text-white placeholder-slate-500 focus:outline-none focus:border-emerald-500"
            />

            <button
              type="submit"
              disabled={loading}
              className="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white text-sm font-semibold rounded-lg transition flex items-center gap-2 cursor-pointer"
            >
              {loading ? <RefreshCw className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
              Run Model
            </button>

            <button
              type="button"
              onClick={handleExportExcel}
              disabled={!data || downloading || loading}
              className="px-4 py-2 bg-slate-800 hover:bg-slate-700 disabled:opacity-40 border border-slate-700 text-slate-100 text-sm font-medium rounded-lg transition flex items-center gap-2 cursor-pointer"
            >
              <Download className="h-4 w-4 text-emerald-400" />
              {downloading ? "Building..." : "Export Excel"}
            </button>
          </form>
        </div>

        {/* Quick Presets Bar */}
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pb-3 flex items-center gap-2 overflow-x-auto">
          <span className="text-xs font-mono text-slate-500 uppercase mr-1">Quick Coverage:</span>
          {QUICK_TICKERS.map((sym) => (
            <button
              key={sym}
              onClick={() => handleQuickSelect(sym)}
              className={`px-2.5 py-1 rounded text-xs font-mono transition cursor-pointer ${
                data?.ticker === sym
                  ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/40"
                  : "bg-[#131b2e] text-slate-400 hover:text-white border border-slate-800"
              }`}
            >
              {sym}
            </button>
          ))}
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">
        {/* Error Banner */}
        {error && (
          <div className="p-4 rounded-xl bg-rose-950/50 border border-rose-500/40 flex items-start gap-3 text-rose-200">
            <ShieldAlert className="h-5 w-5 text-rose-400 shrink-0 mt-0.5" />
            <div className="text-sm">
              <p className="font-semibold text-rose-300">Valuation Engine Alert</p>
              <p className="mt-0.5">{error}</p>
            </div>
          </div>
        )}

        {/* Loading Skeleton */}
        {loading && !data && (
          <div className="py-24 text-center space-y-3">
            <RefreshCw className="h-8 w-8 text-emerald-400 animate-spin mx-auto" />
            <p className="text-sm font-mono text-slate-400">
              Pulling live market data, peer multiples, and historical financials...
            </p>
          </div>
        )}

        {data && currentScenarioData && (
          <>
            {/* Company Title & Scenario Switcher */}
            <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 bg-[#0e1525] border border-slate-800 rounded-xl p-5">
              <div>
                <div className="flex items-center gap-3">
                  <Building2 className="h-5 w-5 text-emerald-400" />
                  <h2 className="text-2xl font-bold text-white">
                    {data.comps_summary.Company}{" "}
                    <span className="text-slate-400 font-mono text-lg">({data.ticker})</span>
                  </h2>
                </div>
                <p className="text-xs font-mono text-slate-400 mt-1">
                  Peer Group: <span className="text-slate-200">{data.peers.join(", ")}</span> • Market Cap:{" "}
                  <span className="text-slate-200">{fmtNum(data.comps_summary["Market Cap ($B)"], 2, "$", "B")}</span>
                </p>
              </div>

              {/* Bear / Base / Bull Toggle */}
              <div className="flex items-center bg-[#090d16] p-1 rounded-lg border border-slate-800 self-start">
                {(["Bear", "Base", "Bull"] as const).map((scen) => {
                  const isSelected = activeScenario === scen;
                  const activeColors =
                    scen === "Bear"
                      ? "bg-rose-500/20 text-rose-300 border-rose-500/40"
                      : scen === "Bull"
                      ? "bg-emerald-500/20 text-emerald-300 border-emerald-500/40"
                      : "bg-sky-500/20 text-sky-300 border-sky-500/40";

                  return (
                    <button
                      key={scen}
                      onClick={() => setActiveScenario(scen)}
                      className={`px-4 py-1.5 rounded-md text-xs font-mono font-semibold border transition cursor-pointer ${
                        isSelected
                          ? activeColors
                          : "border-transparent text-slate-400 hover:text-slate-200"
                      }`}
                    >
                      {scen.toUpperCase()} CASE
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Top 4 KPI Cards */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              {/* Card 1: Current Market Price */}
              <div className="bg-[#0e1525] border border-slate-800 rounded-xl p-5">
                <div className="flex items-center justify-between text-slate-400 text-xs font-mono uppercase">
                  <span>Current Share Price</span>
                  <DollarSign className="h-4 w-4 text-slate-500" />
                </div>
                <div className="mt-2 text-2xl font-bold font-mono text-white">
                  {fmtNum(currentPrice, 2, "$")}
                </div>
                <div className="mt-1 text-xs text-slate-400 font-mono">
                  Net Debt: {fmtNum(data.comps_summary["Total Debt ($B)"] - data.comps_summary["Total Cash ($B)"], 2, "$", "B")}
                </div>
              </div>

              {/* Card 2: Implied DCF Fair Value */}
              {(() => {
                const implied = currentScenarioData.summary["Implied Share Price ($)"];
                const upside = currentScenarioData.summary["Upside / Downside (%)"];
                const isPositive = upside >= 0;
                return (
                  <div className="bg-[#0e1525] border border-slate-800 rounded-xl p-5">
                    <div className="flex items-center justify-between text-slate-400 text-xs font-mono uppercase">
                      <span>DCF Fair Value ({activeScenario})</span>
                      {isPositive ? (
                        <TrendingUp className="h-4 w-4 text-emerald-400" />
                      ) : (
                        <TrendingDown className="h-4 w-4 text-rose-400" />
                      )}
                    </div>
                    <div className="mt-2 flex items-baseline gap-2.5">
                      <span className="text-2xl font-bold font-mono text-white">
                        {fmtNum(implied, 2, "$")}
                      </span>
                      <span
                        className={`text-xs font-mono font-semibold px-2 py-0.5 rounded ${
                          isPositive
                            ? "bg-emerald-500/15 text-emerald-400"
                            : "bg-rose-500/15 text-rose-400"
                        }`}
                      >
                        {upside >= 0 ? "+" : ""}
                        {fmtNum(upside, 1, "", "%")}
                      </span>
                    </div>
                    <div className="mt-1 text-xs text-slate-400 font-mono">
                      Enterprise Value:{" "}
                      {fmtNum(currentScenarioData.summary["Implied Enterprise Value ($B)"], 2, "$", "B")}
                    </div>
                  </div>
                );
              })()}

              {/* Card 3: CAPM WACC */}
              <div className="bg-[#0e1525] border border-slate-800 rounded-xl p-5">
                <div className="flex items-center justify-between text-slate-400 text-xs font-mono uppercase">
                  <span>Applied WACC ({activeScenario})</span>
                  <Percent className="h-4 w-4 text-sky-400" />
                </div>
                <div className="mt-2 text-2xl font-bold font-mono text-white">
                  {fmtNum(currentScenarioData.summary["Applied WACC (%)"], 2, "", "%")}
                </div>
                <div className="mt-1 text-xs text-slate-400 font-mono">
                  Base WACC: {fmtNum(data.wacc.WACC * 100, 2, "", "%")} • Beta: {fmtNum(data.wacc.Beta, 2)}
                </div>
              </div>

              {/* Card 4: Trading Comps Implied */}
              <div className="bg-[#0e1525] border border-slate-800 rounded-xl p-5">
                <div className="flex items-center justify-between text-slate-400 text-xs font-mono uppercase">
                  <span>Comps Implied (EV/EBITDA)</span>
                  <Layers className="h-4 w-4 text-amber-400" />
                </div>
                <div className="mt-2 text-2xl font-bold font-mono text-white">
                  {fmtNum(data.comps_summary["Implied Price (EV/EBITDA) ($)"], 2, "$")}
                </div>
                <div className="mt-1 text-xs text-slate-400 font-mono">
                  Peer Median: {fmtNum(data.comps_summary["Peer Median EV/EBITDA"], 1, "", "x")} EV/EBITDA
                </div>
              </div>
            </div>

            {/* 5-Year DCF Projection Table */}
            <section className="bg-[#0e1525] border border-slate-800 rounded-xl overflow-hidden">
              <div className="px-6 py-4 border-b border-slate-800 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                <div>
                  <h3 className="text-base font-bold text-white">
                    5-Year Unlevered Free Cash Flow Projection ({activeScenario} Case)
                  </h3>
                  <p className="text-xs text-slate-400">
                    All dollar figures in USD Billions ($B) • Terminal Growth:{" "}
                    {fmtNum(currentScenarioData.summary["Terminal Growth (%)"], 2, "", "%")}
                  </p>
                </div>
                <div className="text-xs font-mono text-slate-400">
                  PV of 5Y UFCF:{" "}
                  <span className="text-white font-semibold">
                    {fmtNum(currentScenarioData.summary["PV of 5Y UFCF ($B)"], 2, "$", "B")}
                  </span>{" "}
                  | PV of TV:{" "}
                  <span className="text-white font-semibold">
                    {fmtNum(currentScenarioData.summary["PV of Terminal Value ($B)"], 2, "$", "B")}
                  </span>
                </div>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-xs font-mono">
                  <thead>
                    <tr className="bg-[#131b2e] text-slate-400 border-b border-slate-800">
                      {currentScenarioData.projection.length > 0 &&
                        Object.keys(currentScenarioData.projection[0]).map((col) => (
                          <th key={col} className="py-3 px-4 font-semibold whitespace-nowrap">
                            {col}
                          </th>
                        ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60">
                    {currentScenarioData.projection.map((row, idx) => (
                      <tr key={idx} className="hover:bg-slate-800/30 transition">
                        {Object.entries(row).map(([key, val], cIdx) => (
                          <td
                            key={key}
                            className={`py-3 px-4 whitespace-nowrap ${
                              cIdx === 0 ? "font-bold text-emerald-400" : "text-slate-200"
                            }`}
                          >
                            {typeof val === "number" ? fmtNum(val, 2) : val}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>

            {/* Two-Column Grid: Trading Comps + Sensitivity Matrix */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
              {/* Trading Comps Table (7 cols) */}
              <section className="lg:col-span-7 bg-[#0e1525] border border-slate-800 rounded-xl overflow-hidden">
                <div className="px-6 py-4 border-b border-slate-800">
                  <h3 className="text-base font-bold text-white">Public Trading Comparables</h3>
                  <p className="text-xs text-slate-400">
                    Live enterprise multiples across {data.ticker} and selected peers
                  </p>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse text-xs font-mono">
                    <thead>
                      <tr className="bg-[#131b2e] text-slate-400 border-b border-slate-800">
                        <th className="py-3 px-4">Ticker</th>
                        <th className="py-3 px-3 text-right">Price</th>
                        <th className="py-3 px-3 text-right">EV ($B)</th>
                        <th className="py-3 px-3 text-right">EV/Rev</th>
                        <th className="py-3 px-3 text-right">EV/EBITDA</th>
                        <th className="py-3 px-3 text-right">Fwd P/E</th>
                        <th className="py-3 px-4 text-right">Beta</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/60">
                      {data.comps_table.map((row) => (
                        <tr
                          key={row.Ticker}
                          className={
                            row.Is_Target
                              ? "bg-emerald-500/10 text-white font-semibold"
                              : "hover:bg-slate-800/30 text-slate-300"
                          }
                        >
                          <td className="py-3 px-4">
                            <span className={row.Is_Target ? "text-emerald-400 font-bold" : "text-white"}>
                              {row.Ticker}
                            </span>
                          </td>
                          <td className="py-3 px-3 text-right">{fmtNum(row["Price ($)"], 2, "$")}</td>
                          <td className="py-3 px-3 text-right">{fmtNum(row["EV ($B)"], 1, "$")}</td>
                          <td className="py-3 px-3 text-right">
                            {row["EV / Revenue"] ? `${fmtNum(row["EV / Revenue"], 1)}x` : "N/A"}
                          </td>
                          <td className="py-3 px-3 text-right">
                            {row["EV / EBITDA"] ? `${fmtNum(row["EV / EBITDA"], 1)}x` : "N/A"}
                          </td>
                          <td className="py-3 px-3 text-right">
                            {row["Forward P/E"] ? `${fmtNum(row["Forward P/E"], 1)}x` : "N/A"}
                          </td>
                          <td className="py-3 px-4 text-right">{fmtNum(row.Beta, 2)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>

              {/* Sensitivity Matrix 5x5 (5 cols) */}
              <section className="lg:col-span-5 bg-[#0e1525] border border-slate-800 rounded-xl overflow-hidden">
                <div className="px-6 py-4 border-b border-slate-800">
                  <h3 className="text-base font-bold text-white">DCF Sensitivity Matrix ($ / Share)</h3>
                  <p className="text-xs text-slate-400">
                    WACC (rows) vs. Terminal Growth Rate (columns) • Current: {fmtNum(currentPrice, 2, "$")}
                  </p>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-center border-collapse text-xs font-mono">
                    <thead>
                      <tr className="bg-[#131b2e] text-slate-400 border-b border-slate-800">
                        {data.sensitivity_matrix.length > 0 &&
                          Object.keys(data.sensitivity_matrix[0]).map((col) => (
                            <th key={col} className="py-3 px-2.5 font-semibold whitespace-nowrap">
                              {col}
                            </th>
                          ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/60">
                      {data.sensitivity_matrix.map((row, rIdx) => (
                        <tr key={rIdx}>
                          {Object.entries(row).map(([colKey, val], cIdx) => {
                            if (cIdx === 0) {
                              return (
                                <td
                                  key={colKey}
                                  className="py-3 px-2.5 font-bold bg-[#131b2e]/60 text-slate-300 whitespace-nowrap"
                                >
                                  {val}
                                </td>
                              );
                            }
                            const numVal = typeof val === "number" ? val : parseFloat(String(val));
                            const isAboveMarket = !Number.isNaN(numVal) && numVal > currentPrice;
                            return (
                              <td
                                key={colKey}
                                className={`py-3 px-2.5 whitespace-nowrap font-medium ${
                                  isAboveMarket
                                    ? "bg-emerald-500/15 text-emerald-300"
                                    : "bg-rose-500/10 text-rose-300"
                                }`}
                              >
                                {typeof val === "number" ? fmtNum(val, 2, "$") : val}
                              </td>
                            );
                          })}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            </div>
          </>
        )}
      </main>
    </div>
  );
}