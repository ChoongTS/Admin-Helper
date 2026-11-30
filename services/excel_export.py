"""Convert per-user-month markdown receipts → .xlsx via openpyxl."""
import os
from datetime import datetime
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

from services.markdown_store import read_receipts

EXPORT_DIR = "data/exports"

_HEADER_FILL = PatternFill(start_color="2E75B6", end_color="2E75B6", fill_type="solid")
_HEADER_FONT = Font(bold=True, color="FFFFFF")
_TOTAL_FILL = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")
_TOTAL_FONT = Font(bold=True)
_BORDER = Border(
    left=Side(style="thin", color="CCCCCC"),
    right=Side(style="thin", color="CCCCCC"),
    top=Side(style="thin", color="CCCCCC"),
    bottom=Side(style="thin", color="CCCCCC"),
)

COLUMNS = ["#", "Date", "Vendor", "Items", "Total (RM)", "Category"]
COL_WIDTHS = [6, 14, 24, 40, 14, 14]


def export_user_month(user_id: int, year_month: str = None) -> str:
    """Generate xlsx for a user-month. Returns path to file (or empty string if no data)."""
    receipts = read_receipts(user_id, year_month)
    if not receipts:
        return ""

    ym = year_month or datetime.now().strftime("%Y-%m")
    os.makedirs(EXPORT_DIR, exist_ok=True)
    out_path = os.path.join(EXPORT_DIR, f"receipts_{user_id}_{ym}.xlsx")

    wb = Workbook()
    ws = wb.active
    ws.title = ym

    for i, col_name in enumerate(COLUMNS, start=1):
        cell = ws.cell(row=1, column=i, value=col_name)
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = _BORDER
        ws.column_dimensions[cell.column_letter].width = COL_WIDTHS[i - 1]

    for r_idx, r in enumerate(receipts, start=2):
        ws.cell(row=r_idx, column=1, value=r["num"]).border = _BORDER
        ws.cell(row=r_idx, column=2, value=r["date"]).border = _BORDER
        ws.cell(row=r_idx, column=3, value=r["vendor"]).border = _BORDER
        ws.cell(row=r_idx, column=4, value=r["items"]).border = _BORDER
        total_cell = ws.cell(row=r_idx, column=5, value=r["total"])
        total_cell.number_format = "#,##0.00"
        total_cell.border = _BORDER
        ws.cell(row=r_idx, column=6, value=r["category"]).border = _BORDER

    total_row = len(receipts) + 2
    ws.cell(row=total_row, column=4, value="TOTAL").font = _TOTAL_FONT
    ws.cell(row=total_row, column=4).fill = _TOTAL_FILL
    ws.cell(row=total_row, column=4).alignment = Alignment(horizontal="right")
    total_formula = ws.cell(row=total_row, column=5, value=f"=SUM(E2:E{total_row - 1})")
    total_formula.number_format = "#,##0.00"
    total_formula.font = _TOTAL_FONT
    total_formula.fill = _TOTAL_FILL
    for col in range(1, 7):
        ws.cell(row=total_row, column=col).border = _BORDER

    ws.freeze_panes = "A2"
    wb.save(out_path)
    return out_path
