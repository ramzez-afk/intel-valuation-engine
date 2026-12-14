import os
import pandas as pd
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from valuation import run_trading_comps, calculate_wacc, run_dcf_model


# Wall Street Color Palette & Typography
FONT_FAMILY = "Calibri"
HEADER_FILL = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
SUBHEADER_FILL = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
ACCENT_FILL = PatternFill(start_color="F2F4F8", end_color="F2F4F8", fill_type="solid")

FONT_HEADER = Font(name=FONT_FAMILY, size=11, bold=True, color="FFFFFF")
FONT_TITLE = Font(name=FONT_FAMILY, size=14, bold=True, color="1F4E78")
FONT_SECTION = Font(name=FONT_FAMILY, size=11, bold=True, color="1F4E78")
FONT_INPUT = Font(name=FONT_FAMILY, size=10, bold=False, color="0000FF")    # Blue = Hardcoded Input
FONT_FORMULA = Font(name=FONT_FAMILY, size=10, bold=False, color="000000")  # Black = Same-Sheet Formula
FONT_LINK = Font(name=FONT_FAMILY, size=10, bold=False, color="008000")     # Green = Cross-Sheet Link
FONT_BOLD_FORMULA = Font(name=FONT_FAMILY, size=10, bold=True, color="000000")
FONT_BOLD_LINK = Font(name=FONT_FAMILY, size=10, bold=True, color="008000")

THIN_GRAY = Side(border_style="thin", color="D9D9D9")
DOUBLE_BOTTOM = Side(border_style="double", color="000000")
TOP_THIN = Side(border_style="thin", color="000000")

BORDER_DATA = Border(left=THIN_GRAY, right=THIN_GRAY, top=THIN_GRAY, bottom=THIN_GRAY)
BORDER_TOTAL = Border(top=TOP_THIN, bottom=DOUBLE_BOTTOM)


def auto_fit_columns(ws, min_width: int = 12, max_width: int = 34) -> None:
    for col in ws.columns:
        col_letter = get_column_letter(col[0].column)
        max_len = 0
        for cell in col:
            val = str(cell.value or "")
            if val.startswith("="):
                val = "123,456.78"
            max_len = max(max_len, len(val))
        ws.column_dimensions[col_letter].width = max(min_width, min(max_len + 4, max_width))


def build_excel_model(output_path: str = "output/INTC_Valuation_Model.xlsx") -> None:
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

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

    wb = openpyxl.Workbook()
    ws_exec = wb.active
    ws_exec.title = "Executive_Summary"
    ws_comps = wb.create_sheet(title="Trading_Comps")
    ws_wacc = wb.create_sheet(title="WACC_Assumptions")
    ws_dcf = wb.create_sheet(title="DCF_Model")

    for ws in [ws_exec, ws_comps, ws_wacc, ws_dcf]:
        ws.views.sheetView[0].showGridLines = True

    # =========================================================================
    # TAB 2: TRADING COMPS
    # =========================================================================
    ws_comps["B2"] = "SEMICONDUCTOR PEER GROUP — TRADING COMPS ($B, except per share)"
    ws_comps["B2"].font = FONT_TITLE

    headers = [
        "Ticker", "Company", "Share Price ($)", "Market Cap ($B)",
        "Total Debt ($B)", "Total Cash ($B)", "Enterprise Value ($B)",
        "LTM Revenue ($B)", "LTM EBITDA ($B)", "EV / Revenue", "EV / EBITDA"
    ]
    start_row = 4
    for idx, h in enumerate(headers, start=2):
        cell = ws_comps.cell(row=start_row, column=idx, value=h)
        cell.font = FONT_HEADER
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    # Populate rows (INTC first, then Peers)
    ordered_df = pd.concat([
        comps_df[comps_df["Ticker"] == "INTC"],
        comps_df[comps_df["Ticker"] != "INTC"]
    ]).reset_index(drop=True)

    for i, row in ordered_df.iterrows():
        r = start_row + 1 + i
        ws_comps.cell(row=r, column=2, value=row["Ticker"]).font = FONT_INPUT
        ws_comps.cell(row=r, column=3, value=row["Company"]).font = FONT_INPUT

        c_price = ws_comps.cell(row=r, column=4, value=float(row["Price ($)"]))
        c_mcap = ws_comps.cell(row=r, column=5, value=float(row["Market Cap ($B)"]))
        c_debt = ws_comps.cell(row=r, column=6, value=float(row["Total Debt ($B)"]))
        c_cash = ws_comps.cell(row=r, column=7, value=float(row["Total Cash ($B)"]))

        # Dynamic EV formula: Market Cap + Debt - Cash
        c_ev = ws_comps.cell(row=r, column=8, value=f"=E{r}+F{r}-G{r}")
        c_rev = ws_comps.cell(row=r, column=9, value=float(row["LTM Revenue ($B)"]))
        c_ebitda = ws_comps.cell(row=r, column=10, value=float(row["LTM EBITDA ($B)"]))

        # Dynamic Multiples with IFERROR guard
        c_ev_rev = ws_comps.cell(row=r, column=11, value=f"=IF(I{r}>0, H{r}/I{r}, \"\")")
        c_ev_ebitda = ws_comps.cell(row=r, column=12, value=f"=IF(J{r}>0, H{r}/J{r}, \"\")")

        for c in [c_price, c_mcap, c_debt, c_cash, c_rev, c_ebitda]:
            c.font = FONT_INPUT
            c.number_format = "#,##0.00"
        c_ev.font = FONT_FORMULA
        c_ev.number_format = "#,##0.00"
        for c in [c_ev_rev, c_ev_ebitda]:
            c.font = FONT_FORMULA
            c.number_format = '0.00"x"'

        for col_i in range(2, 13):
            ws_comps.cell(row=r, column=col_i).border = BORDER_DATA
            if i == 0:
                ws_comps.cell(row=r, column=col_i).fill = SUBHEADER_FILL

    # Peer Benchmarks (Rows 6 to 10 exclude INTC on Row 5)
    peer_start = start_row + 2
    peer_end = start_row + len(ordered_df)
    med_row = peer_end + 1
    mean_row = peer_end + 2

    ws_comps.cell(row=med_row, column=3, value="Peer Median (Excl. INTC)").font = FONT_BOLD_FORMULA
    ws_comps.cell(row=mean_row, column=3, value="Peer Mean (Excl. INTC)").font = FONT_BOLD_FORMULA

    for col_i in range(4, 13):
        col_let = get_column_letter(col_i)
        c_med = ws_comps.cell(row=med_row, column=col_i, value=f"=MEDIAN({col_let}{peer_start}:{col_let}{peer_end})")
        c_mean = ws_comps.cell(row=mean_row, column=col_i, value=f"=AVERAGE({col_let}{peer_start}:{col_let}{peer_end})")
        c_med.font = FONT_BOLD_FORMULA
        c_mean.font = FONT_BOLD_FORMULA
        c_med.border = BORDER_TOTAL
        c_mean.border = BORDER_TOTAL
        fmt = '0.00"x"' if col_i >= 11 else "#,##0.00"
        c_med.number_format = fmt
        c_mean.number_format = fmt

    # Implied Valuation Bridge on Trading_Comps
    bridge_row = mean_row + 3
    ws_comps.cell(row=bridge_row, column=2, value="IMPLIED INTC VALUATION (PEER MEDIAN)").font = FONT_SECTION
    ws_comps.cell(row=bridge_row + 1, column=3, value="Implied Diluted Shares (B)").font = FONT_FORMULA
    c_shares = ws_comps.cell(row=bridge_row + 1, column=4, value="=E5/D5")
    c_shares.font = FONT_FORMULA
    c_shares.number_format = "0.000"

    ws_comps.cell(row=bridge_row + 2, column=3, value="Implied EV via EV/Revenue ($B)").font = FONT_FORMULA
    c_imp_ev_rev = ws_comps.cell(row=bridge_row + 2, column=4, value=f"=I5*K{med_row}")
    c_imp_ev_rev.font = FONT_FORMULA
    c_imp_ev_rev.number_format = "#,##0.00"

    ws_comps.cell(row=bridge_row + 3, column=3, value="Implied Share Price (EV/Revenue) ($)").font = FONT_BOLD_FORMULA
    c_imp_p_rev = ws_comps.cell(row=bridge_row + 3, column=4, value=f"=(D{bridge_row+2}-F5+G5)/D{bridge_row+1}")
    c_imp_p_rev.font = FONT_BOLD_FORMULA
    c_imp_p_rev.number_format = "$#,##0.00"

    ws_comps.cell(row=bridge_row + 4, column=3, value="Implied EV via EV/EBITDA ($B)").font = FONT_FORMULA
    c_imp_ev_eb = ws_comps.cell(row=bridge_row + 4, column=4, value=f"=J5*L{med_row}")
    c_imp_ev_eb.font = FONT_FORMULA
    c_imp_ev_eb.number_format = "#,##0.00"

    ws_comps.cell(row=bridge_row + 5, column=3, value="Implied Share Price (EV/EBITDA) ($)").font = FONT_BOLD_FORMULA
    c_imp_p_eb = ws_comps.cell(row=bridge_row + 5, column=4, value=f"=(D{bridge_row+4}-F5+G5)/D{bridge_row+1}")
    c_imp_p_eb.font = FONT_BOLD_FORMULA
    c_imp_p_eb.number_format = "$#,##0.00"

    # =========================================================================
    # TAB 3: WACC & ASSUMPTIONS
    # =========================================================================
    ws_wacc["B2"] = "INTEL CORPORATION (INTC) — WACC & DCF ASSUMPTIONS"
    ws_wacc["B2"].font = FONT_TITLE

    wacc_rows = [
        ("CAPM & Cost of Capital Inputs", None, None, True),
        ("Risk-Free Rate (10Y US Treasury)", wacc_data["Risk-Free Rate"], "0.00%", False),
        ("Equity Risk Premium (ERP)", wacc_data["Equity Risk Premium"], "0.00%", False),
        ("INTC Levered Beta", wacc_data["Beta"], "0.00", False),
        ("Cost of Equity (Ke)", "=C5+C6*C7", "0.00%", "formula"),
        ("Pre-Tax Cost of Debt", 0.055, "0.00%", False),
        ("Marginal Corporate Tax Rate", 0.21, "0.00%", False),
        ("After-Tax Cost of Debt (Kd)", "=C9*(1-C10)", "0.00%", "formula"),
        ("Market Cap ($B)", "=Trading_Comps!E5", "#,##0.00", "link"),
        ("Total Debt ($B)", "=Trading_Comps!F5", "#,##0.00", "link"),
        ("Equity Weight (%)", "=C12/(C12+C13)", "0.0%", "formula"),
        ("Debt Weight (%)", "=C13/(C12+C13)", "0.0%", "formula"),
        ("Calculated WACC", "=(C8*C14)+(C11*C15)", "0.00%", "bold_formula"),
        ("Terminal Growth Rate (g)", 0.025, "0.00%", False),
    ]

    for idx, (label, val, num_fmt, style_type) in enumerate(wacc_rows, start=4):
        c_lbl = ws_wacc.cell(row=idx, column=2, value=label)
        if style_type is True:
            c_lbl.font = FONT_SECTION
            continue
        c_lbl.font = FONT_FORMULA
        c_lbl.border = BORDER_DATA
        c_val = ws_wacc.cell(row=idx, column=3, value=val)
        c_val.number_format = num_fmt
        c_val.border = BORDER_DATA
        if style_type == "formula":
            c_val.font = FONT_FORMULA
        elif style_type == "bold_formula":
            c_val.font = FONT_BOLD_FORMULA
            c_val.fill = SUBHEADER_FILL
        elif style_type == "link":
            c_val.font = FONT_LINK
        else:
            c_val.font = FONT_INPUT

    # =========================================================================
    # TAB 4: 5-YEAR DCF MODEL
    # =========================================================================
    ws_dcf["B2"] = "INTEL CORPORATION (INTC) — 5-YEAR UNLEVERED DCF MODEL ($B)"
    ws_dcf["B2"].font = FONT_TITLE

    periods = ["Base FY", "Year 1", "Year 2", "Year 3", "Year 4", "Year 5"]
    for idx, p in enumerate(periods, start=3):
        c = ws_dcf.cell(row=4, column=idx, value=p)
        c.font = FONT_HEADER
        c.fill = HEADER_FILL
        c.alignment = Alignment(horizontal="center")

    # Operating Drivers
    rev_growth = [None, 0.06, 0.08, 0.09, 0.08, 0.06]
    ebit_margin = [None, 0.08, 0.12, 0.16, 0.19, 0.21]

    driver_specs = [
        (5, "Revenue Growth (%)", rev_growth, "0.0%"),
        (6, "EBIT Margin (%)", ebit_margin, "0.0%"),
        (7, "D&A (% of Revenue)", [None, 0.18, 0.18, 0.18, 0.18, 0.18], "0.0%"),
        (8, "CapEx (% of Revenue)", [None, 0.22, 0.22, 0.22, 0.22, 0.22], "0.0%"),
        (9, "Change in NWC (% of Rev)", [None, 0.01, 0.01, 0.01, 0.01, 0.01], "0.0%"),
    ]

    for r, label, vals, fmt in driver_specs:
        ws_dcf.cell(row=r, column=2, value=label).font = FONT_FORMULA
        for idx, v in enumerate(vals, start=3):
            cell = ws_dcf.cell(row=r, column=idx, value=v)
            if v is not None:
                cell.font = FONT_INPUT
                cell.number_format = fmt
            cell.border = BORDER_DATA

    # Cash Flow Lines (Rows 11 to 19)
    cf_labels = [
        (11, "Revenue ($B)", True),
        (12, "EBIT ($B)", False),
        (13, "NOPAT ($B)", False),
        (14, "(+) D&A ($B)", False),
        (15, "(-) CapEx ($B)", False),
        (16, "(-) Change in NWC ($B)", False),
        (17, "Unlevered Free Cash Flow (UFCF)", True),
        (18, "Discount Factor", False),
        (19, "Present Value of UFCF ($B)", True),
    ]
    for r, lbl, is_bold in cf_labels:
        cell = ws_dcf.cell(row=r, column=2, value=lbl)
        cell.font = FONT_BOLD_FORMULA if is_bold else FONT_FORMULA
        cell.border = BORDER_DATA

    # Base FY Revenue
    c_base_rev = ws_dcf.cell(row=11, column=3, value=float(dcf_summary["Base FY Revenue ($B)"]))
    c_base_rev.font = FONT_INPUT
    c_base_rev.number_format = "#,##0.00"
    c_base_rev.border = BORDER_DATA

    for i in range(1, 6):
        col = 3 + i
        prev_col_let = get_column_letter(col - 1)
        col_let = get_column_letter(col)

        c_rev = ws_dcf.cell(row=11, column=col, value=f"={prev_col_let}11*(1+{col_let}5)")
        c_ebit = ws_dcf.cell(row=12, column=col, value=f"={col_let}11*{col_let}6")
        c_nopat = ws_dcf.cell(row=13, column=col, value=f"={col_let}12*(1-WACC_Assumptions!$C$10)")
        c_da = ws_dcf.cell(row=14, column=col, value=f"={col_let}11*{col_let}7")
        c_capex = ws_dcf.cell(row=15, column=col, value=f"={col_let}11*{col_let}8")
        c_nwc = ws_dcf.cell(row=16, column=col, value=f"={col_let}11*{col_let}9")
        c_ufcf = ws_dcf.cell(row=17, column=col, value=f"={col_let}13+{col_let}14-{col_let}15-{col_let}16")
        c_df = ws_dcf.cell(row=18, column=col, value=f"=1/((1+WACC_Assumptions!$C$16)^{i})")
        c_pv = ws_dcf.cell(row=19, column=col, value=f"={col_let}17*{col_let}18")

        for c in [c_rev, c_ebit, c_nopat, c_da, c_capex, c_nwc, c_ufcf, c_pv]:
            c.font = FONT_FORMULA
            c.number_format = "#,##0.00"
            c.border = BORDER_DATA
        c_ufcf.font = FONT_BOLD_FORMULA
        c_pv.font = FONT_BOLD_FORMULA
        c_pv.fill = ACCENT_FILL
        c_df.font = FONT_LINK
        c_df.number_format = "0.0000"
        c_df.border = BORDER_DATA

    # DCF Valuation Bridge (Rows 21 to 28)
    bridge_dcf = [
        (21, "DCF VALUATION BRIDGE", None, None, "section"),
        (22, "Cumulative PV of 5Y UFCF ($B)", "=SUM(D19:H19)", "#,##0.00", "formula"),
        (23, "Terminal Value (Gordon Growth) ($B)", "=H17*(1+WACC_Assumptions!C17)/(WACC_Assumptions!C16-WACC_Assumptions!C17)", "#,##0.00", "link"),
        (24, "PV of Terminal Value ($B)", "=C23*H18", "#,##0.00", "formula"),
        (25, "Implied Enterprise Value ($B)", "=C22+C24", "#,##0.00", "bold_formula"),
        (26, "(+) Total Cash ($B)", "=Trading_Comps!G5", "#,##0.00", "link"),
        (27, "(-) Total Debt ($B)", "=Trading_Comps!F5", "#,##0.00", "link"),
        (28, "Implied Equity Value ($B)", "=C25+C26-C27", "#,##0.00", "bold_formula"),
        (29, "Implied DCF Share Price ($)", f"=C28/Trading_Comps!D{bridge_row+1}", "$#,##0.00", "bold_link"),
    ]

    for r, lbl, formula, fmt, st in bridge_dcf:
        c_l = ws_dcf.cell(row=r, column=2, value=lbl)
        if st == "section":
            c_l.font = FONT_SECTION
            continue
        c_l.font = FONT_BOLD_FORMULA if "bold" in st else FONT_FORMULA
        c_l.border = BORDER_DATA
        c_v = ws_dcf.cell(row=r, column=3, value=formula)
        c_v.number_format = fmt
        c_v.border = BORDER_DATA
        if st == "formula":
            c_v.font = FONT_FORMULA
        elif st == "bold_formula":
            c_v.font = FONT_BOLD_FORMULA
            c_v.fill = SUBHEADER_FILL
        elif st == "link":
            c_v.font = FONT_LINK
        elif st == "bold_link":
            c_v.font = FONT_BOLD_LINK
            c_v.fill = SUBHEADER_FILL

    # =========================================================================
    # TAB 1: EXECUTIVE SUMMARY
    # =========================================================================
    ws_exec["B2"] = "INTEL CORPORATION (NASDAQ: INTC) — VALUATION SUMMARY"
    ws_exec["B2"].font = FONT_TITLE

    exec_headers = ["Valuation Methodology", "Implied EV ($B)", "Implied Share Price ($)", "Upside / (Downside) vs Current"]
    for idx, h in enumerate(exec_headers, start=2):
        c = ws_exec.cell(row=4, column=idx, value=h)
        c.font = FONT_HEADER
        c.fill = HEADER_FILL
        c.alignment = Alignment(horizontal="center")

    summary_rows = [
        ("Current Market Trading", "=Trading_Comps!H5", "=Trading_Comps!D5", "=D5/$D$5-1"),
        ("Trading Comps — Peer Median EV/EBITDA", f"=Trading_Comps!D{bridge_row+4}", f"=Trading_Comps!D{bridge_row+5}", "=D6/$D$5-1"),
        ("Trading Comps — Peer Median EV/Revenue", f"=Trading_Comps!D{bridge_row+2}", f"=Trading_Comps!D{bridge_row+3}", "=D7/$D$5-1"),
        ("Intrinsic Valuation — 5Y Unlevered DCF", "=DCF_Model!C25", "=DCF_Model!C29", "=D8/$D$5-1"),
    ]

    for idx, (meth, ev_f, p_f, up_f) in enumerate(summary_rows, start=5):
        c_m = ws_exec.cell(row=idx, column=2, value=meth)
        c_e = ws_exec.cell(row=idx, column=3, value=ev_f)
        c_p = ws_exec.cell(row=idx, column=4, value=p_f)
        c_u = ws_exec.cell(row=idx, column=5, value=up_f)

        c_m.font = FONT_BOLD_FORMULA if idx == 5 else FONT_FORMULA
        c_e.font = FONT_LINK
        c_p.font = FONT_BOLD_LINK
        c_u.font = FONT_BOLD_FORMULA

        c_e.number_format = "$#,##0.00"
        c_p.number_format = "$#,##0.00"
        c_u.number_format = "+0.0%;-0.0%;0.0%"

        for c in [c_m, c_e, c_p, c_u]:
            c.border = BORDER_DATA
            if idx == 5:
                c.fill = SUBHEADER_FILL

    ws_exec["B11"] = "KEY INVESTMENT TAKEAWAY"
    ws_exec["B11"].font = FONT_SECTION
    ws_exec["B12"] = (
        f"INTC trades near peer median EV/EBITDA (${comps_summary['Implied Price (EV/EBITDA) ($)']:.2f} implied vs. "
        f"${comps_summary['Current Price ($)']:.2f} market), reflecting a turnaround multiple on depressed earnings, "
        f"while the 5Y DCF (${dcf_summary['Implied DCF Share Price ($)']:.2f}) highlights heavy near-term Foundry CapEx "
        f"and an elevated {wacc_data['WACC']*100:.2f}% WACC (Beta {wacc_data['Beta']:.2f})."
    )
    ws_exec["B12"].font = FONT_FORMULA
    ws_exec.merge_cells("B12:E14")
    ws_exec["B12"].alignment = Alignment(wrap_text=True, vertical="top")

    for ws in [ws_exec, ws_comps, ws_wacc, ws_dcf]:
        auto_fit_columns(ws)
    ws_exec.column_dimensions["B"].width = 40

    wb.save(output_path)
    print(f"Successfully generated institutional Excel model with Sensitivity Table: {output_path}")


if __name__ == "__main__":
    build_excel_model()

