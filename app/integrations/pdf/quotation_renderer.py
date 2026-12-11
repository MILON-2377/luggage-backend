import json
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.modules.quotation.dtos.quotation import (
    QuotationInquiryResult,
    QuotationVersionResult,
)


class QuotationPDFRenderer:
    def render(
        self,
        quotation_number: str,
        status: str,
        valid_until,
        inquiry: QuotationInquiryResult,
        version: QuotationVersionResult,
    ) -> bytes:
        buffer = BytesIO()

        document = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=18 * mm,
            leftMargin=18 * mm,
            topMargin=18 * mm,
            bottomMargin=18 * mm,
        )

        styles = getSampleStyleSheet()
        styles.add(
            ParagraphStyle(
                name="QuotationTitle",
                parent=styles["Title"],
                alignment=TA_CENTER,
                fontSize=20,
                spaceAfter=12,
            )
        )
        styles.add(
            ParagraphStyle(
                name="RightAlign",
                parent=styles["Normal"],
                alignment=TA_RIGHT,
            )
        )

        story = [
            Paragraph("QUOTATION", styles["QuotationTitle"]),
            Paragraph(
                f"<b>Quotation No:</b> {escape(quotation_number)}",
                styles["Normal"],
            ),
            Paragraph(
                f"<b>Version:</b> {version.version_number}",
                styles["Normal"],
            ),
            Paragraph(
                f"<b>Status:</b> {escape(status)}",
                styles["Normal"],
            ),
            Paragraph(
                f"<b>Valid Until:</b> "
                f"{valid_until.strftime('%Y-%m-%d') if valid_until else 'N/A'}",
                styles["Normal"],
            ),
            Spacer(1, 8 * mm),
            Paragraph("CUSTOMER DETAILS", styles["Heading2"]),
            Paragraph(
                f"<b>Customer:</b> {escape(inquiry.customer_name)}",
                styles["Normal"],
            ),
            Paragraph(
                f"<b>Company:</b> {escape(inquiry.company_name or 'N/A')}",
                styles["Normal"],
            ),
            Paragraph(
                f"<b>Email:</b> {escape(inquiry.email)}",
                styles["Normal"],
            ),
            Paragraph(
                f"<b>Phone:</b> {escape(inquiry.phone or 'N/A')}",
                styles["Normal"],
            ),
            Paragraph(
                f"<b>Country:</b> {escape(inquiry.country or 'N/A')}",
                styles["Normal"],
            ),
            Spacer(1, 8 * mm),
            Paragraph("QUOTATION ITEMS", styles["Heading2"]),
        ]

        item_data = [
            [
                "Product",
                "Qty",
                "Unit Price",
                "Discount",
                "Total",
            ]
        ]

        for item in version.items:
            item_data.append(
                [
                    Paragraph(escape(item.product_name), styles["Normal"]),
                    str(item.quantity),
                    f"{version.currency} {item.unit_price:,.2f}",
                    f"{version.currency} {item.discount_amount:,.2f}",
                    f"{version.currency} {item.total_price:,.2f}",
                ]
            )

            if item.description:
                item_data.append(
                    [
                        Paragraph(
                            escape(item.description),
                            styles["Normal"],
                        ),
                        "",
                        "",
                        "",
                        "",
                    ]
                )

            if item.specifications:
                specifications = json.dumps(
                    item.specifications,
                    ensure_ascii=False,
                    default=str,
                )
                item_data.append(
                    [
                        Paragraph(
                            escape(specifications),
                            styles["Normal"],
                        ),
                        "",
                        "",
                        "",
                        "",
                    ]
                )

        items_table = Table(
            item_data,
            colWidths=[65 * mm, 15 * mm, 32 * mm, 32 * mm, 32 * mm],
            repeatRows=1,
        )
        items_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#263445")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )

        story.extend([items_table, Spacer(1, 8 * mm)])

        totals_data = [
            ["Subtotal", f"{version.currency} {version.subtotal:,.2f}"],
            ["Discount", f"{version.currency} {version.discount_amount:,.2f}"],
            ["Shipping", f"{version.currency} {version.shipping_cost:,.2f}"],
            ["Tax", f"{version.currency} {version.tax_amount:,.2f}"],
            ["Total", f"{version.currency} {version.total_amount:,.2f}"],
        ]

        totals_table = Table(
            totals_data,
            colWidths=[45 * mm, 45 * mm],
            hAlign="RIGHT",
        )
        totals_table.setStyle(
            TableStyle(
                [
                    ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                    ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                    ("LINEABOVE", (0, -1), (-1, -1), 1, colors.black),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )

        story.extend([totals_table, Spacer(1, 8 * mm)])

        for label, value in (
            ("Payment Terms", version.payment_terms),
            ("Delivery Terms", version.delivery_terms),
            ("Notes", version.notes),
        ):
            if value:
                story.extend(
                    [
                        Paragraph(label.upper(), styles["Heading3"]),
                        Paragraph(escape(value), styles["Normal"]),
                        Spacer(1, 4 * mm),
                    ]
                )

        document.build(story)
        return buffer.getvalue()
