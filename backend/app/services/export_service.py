from io import BytesIO
from typing import List
from openpyxl import Workbook
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def generate_report_excel(report_data: dict, business_name: str) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Business Summary"
    ws.append([business_name, f"Period: {report_data['start_date']} to {report_data['end_date']}"])
    ws.append([])
    ws.append(["Metric", "Amount (INR)"])
    for k, v in report_data["summary"].items():
        ws.append([k.replace("_", " ").title(), float(v)])

    ws_sales = wb.create_sheet("Sales")
    ws_sales.append(["Invoice #", "Date", "Customer", "Total", "Paid", "Outstanding", "COGS", "Gross Profit"])
    for r in report_data["sales_rows"]:
        ws_sales.append([
            r["transaction_number"],
            r["date"],
            r["contact_name"],
            float(r["total_amount"]),
            float(r["paid_amount"]),
            float(r["outstanding_amount"]),
            float(r["cogs"]),
            float(r["gross_profit"]),
        ])

    ws_pur = wb.create_sheet("Purchases")
    ws_pur.append(["Bill #", "Date", "Supplier", "Total", "Paid", "Outstanding"])
    for r in report_data["purchase_rows"]:
        ws_pur.append([
            r["transaction_number"],
            r["date"],
            r["contact_name"],
            float(r["total_amount"]),
            float(r["paid_amount"]),
            float(r["outstanding_amount"]),
        ])

    ws_prod = wb.create_sheet("Product Profit")
    ws_prod.append(["Product", "Unit", "Quantity", "Sales", "COGS", "Gross Profit"])
    for r in report_data["product_rows"]:
        ws_prod.append([
            r["item_name"],
            r["unit"],
            float(r["quantity"]),
            float(r["sales_amount"]),
            float(r["cogs"]),
            float(r["gross_profit"]),
        ])

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def generate_report_pdf(report_data: dict, business_name: str) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4)
    styles = getSampleStyleSheet()
    elements: List = []

    elements.append(Paragraph(f"<b>{business_name} — Business Report</b>", styles["Title"]))
    elements.append(Paragraph(f"Period: {report_data['start_date']} to {report_data['end_date']}", styles["Normal"]))
    elements.append(Spacer(1, 12))

    summary_rows = [["Metric", "Amount (INR)"]]
    for k, v in report_data["summary"].items():
        val_str = str(v) if k == "incomplete_cost_count" else f"Rs. {v}"
        summary_rows.append([k.replace("_", " ").title(), val_str])

    t = Table(summary_rows, colWidths=[240, 160])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    elements.append(t)
    doc.build(elements)
    return buf.getvalue()


def generate_ledger_pdf(ledger_data: dict, business_name: str) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4)
    styles = getSampleStyleSheet()
    elements: List = []

    contact = ledger_data["contact"]
    elements.append(Paragraph(f"<b>{business_name} — Account Statement (Khata)</b>", styles["Title"]))
    elements.append(Paragraph(f"Contact: {contact['name']} ({contact.get('phone') or 'No Phone'})", styles["Normal"]))
    elements.append(Paragraph(f"Opening Balance: Rs. {ledger_data['opening_balance']} | Closing Balance: Rs. {ledger_data['closing_balance']}", styles["Normal"]))
    elements.append(Spacer(1, 12))

    rows = [["Date", "Description", "Debit (Rs.)", "Credit (Rs.)", "Balance (Rs.)"]]
    for e in ledger_data["entries"]:
        rows.append([
            str(e["date"]),
            e["description"][:42],
            str(e["debit"]),
            str(e["credit"]),
            str(e["running_balance"]),
        ])

    t = Table(rows, colWidths=[70, 190, 75, 75, 80])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    elements.append(t)
    doc.build(elements)
    return buf.getvalue()
