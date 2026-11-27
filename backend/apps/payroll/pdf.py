import io
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from apps.organization.models import CompanySettings
from .models import Payslip


def render_payslip_pdf(payslip: Payslip) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    elements = []

    company = CompanySettings.get_solo()
    item = payslip.payroll_item
    emp = payslip.employee

    elements.append(Paragraph(f"<b>{company.company_name}</b>", styles["Title"]))
    elements.append(Paragraph(f"Payslip for {payslip.year}-{payslip.month:02d} | #{payslip.payslip_number}", styles["Heading3"]))
    elements.append(Spacer(1, 12))

    info_data = [
        ["Employee ID", emp.employee_id, "Employee Name", emp.full_name],
        ["Department", emp.department.name if emp.department else "-", "Designation", emp.designation.title if emp.designation else "-"],
        ["Payable Days", f"{item.payable_days} / {item.total_days}", "LOP Days", str(item.lop_days)],
    ]
    info_table = Table(info_data, colWidths=[100, 160, 100, 160])
    info_table.setStyle(
        TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("BACKGROUND", (0, 0), (0, -1), colors.whitesmoke),
            ("BACKGROUND", (2, 0), (2, -1), colors.whitesmoke),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("PADDING", (0, 0), (-1, -1), 6),
        ])
    )
    elements.append(info_table)
    elements.append(Spacer(1, 16))

    rows = [["Earnings", "Amount (INR)", "Deductions", "Amount (INR)"]]
    earnings = list((item.earnings_breakdown or {}).items())
    if item.arrears_and_reimbursements > 0:
        earnings.append(("ARREARS / REIMB", float(item.arrears_and_reimbursements)))
    deductions = [
        ("EPF (Employee)", float(item.epf_employee)),
        ("ESI (Employee)", float(item.esi_employee)),
        ("Professional Tax", float(item.professional_tax)),
        ("TDS (Income Tax)", float(item.tds)),
        ("Other Deductions", float(item.other_deductions)),
    ]
    max_len = max(len(earnings), len(deductions))
    for i in range(max_len):
        e_name, e_val = earnings[i] if i < len(earnings) else ("", "")
        d_name, d_val = deductions[i] if i < len(deductions) else ("", "")
        rows.append([
            str(e_name),
            f"{e_val:,.2f}" if e_val != "" else "",
            str(d_name),
            f"{d_val:,.2f}" if d_val != "" else "",
        ])

    rows.append([
        "Gross Earnings",
        f"{item.gross_earnings:,.2f}",
        "Total Deductions",
        f"{item.total_deductions:,.2f}",
    ])

    pay_table = Table(rows, colWidths=[160, 100, 160, 100])
    pay_table.setStyle(
        TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("BACKGROUND", (0, -1), (-1, -1), colors.whitesmoke),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
            ("ALIGN", (1, 1), (1, -1), "RIGHT"),
            ("ALIGN", (3, 1), (3, -1), "RIGHT"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("PADDING", (0, 0), (-1, -1), 6),
        ])
    )
    elements.append(pay_table)
    elements.append(Spacer(1, 16))
    elements.append(Paragraph(f"<b>Net Pay: INR {item.net_pay:,.2f}</b>", styles["Heading2"]))
    elements.append(Spacer(1, 12))
    elements.append(Paragraph("This is a system-generated payslip.", styles["Normal"]))

    doc.build(elements)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes
