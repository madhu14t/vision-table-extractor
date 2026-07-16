"""
excel_writer.py
---------------
Turns a list of ExtractedRow objects into a formatted .xlsx file.
"""

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

from extractor import ExtractedRow

HEADER_FILL = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
THIN = Side(style="thin", color="000000")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def build_workbook(rows: list[ExtractedRow], include_source_column: bool = False) -> Workbook:
    wb = Workbook()
    ws = wb.active
    ws.title = "Extracted Data"

    headers = ["Category", "SubCategory", "COMMENTS"]
    if include_source_column:
        headers.append("Source File")
    ws.append(headers)

    for cell in ws[1]:
        cell.font = Font(name="Arial", bold=True)
        cell.fill = HEADER_FILL
        cell.border = BORDER
        cell.alignment = Alignment(vertical="top", wrap_text=True)

    for row in rows:
        values = [row.category, row.subcategory, row.comments]
        if include_source_column:
            values.append(row.source_file)
        ws.append(values)

    for r in ws.iter_rows(min_row=2, max_row=ws.max_row):
        for cell in r:
            cell.font = Font(name="Arial")
            cell.border = BORDER
            cell.alignment = Alignment(vertical="top", wrap_text=True)
        # give comment-heavy rows more vertical room
        longest = max((len(str(c.value)) for c in r), default=0)
        ws.row_dimensions[r[0].row].height = min(600, max(30, longest / 3))

    ws.column_dimensions["A"].width = 30
    ws.column_dimensions["B"].width = 35
    ws.column_dimensions["C"].width = 100
    if include_source_column:
        ws.column_dimensions["D"].width = 25

    return wb


def save_workbook(rows: list[ExtractedRow], out_path: str, include_source_column: bool = False) -> str:
    wb = build_workbook(rows, include_source_column=include_source_column)
    wb.save(out_path)
    return out_path
