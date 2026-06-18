"""PDF generation for client onboarding records and payment records."""
from __future__ import annotations

import base64
import io
from datetime import datetime
from typing import Any, Optional

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfgen import canvas
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

# ── Page geometry ──────────────────────────────────────────────────────────────
PAGE_W, PAGE_H = A4
MARGIN = 1.8 * cm
INNER_W = PAGE_W - 2 * MARGIN

# ── Brand colours ──────────────────────────────────────────────────────────────
NAVY    = colors.HexColor("#1B3A6B")
BLUE    = colors.HexColor("#2E6DA4")
LT_BLUE = colors.HexColor("#EBF3FB")
GRAY_BG = colors.HexColor("#F5F7FA")
BORDER  = colors.HexColor("#D0D7E3")
TEXT    = colors.HexColor("#2C2C2C")
MUTED   = colors.HexColor("#6B7C93")
WHITE   = colors.white


# ── Paragraph style registry ───────────────────────────────────────────────────
def _styles() -> dict:
    return {
        "title": ParagraphStyle(
            "_title", fontSize=22, fontName="Helvetica-Bold",
            textColor=WHITE, alignment=TA_CENTER, leading=28,
        ),
        "subtitle": ParagraphStyle(
            "_subtitle", fontSize=9, fontName="Helvetica",
            textColor=colors.HexColor("#A8CAEC"), alignment=TA_CENTER, leading=14,
        ),
        "ref": ParagraphStyle(
            "_ref", fontSize=7.5, fontName="Helvetica",
            textColor=colors.HexColor("#A8CAEC"), alignment=TA_RIGHT, leading=13,
        ),
        "section": ParagraphStyle(
            "_section", fontSize=10, fontName="Helvetica-Bold",
            textColor=WHITE, leftIndent=6, leading=16,
        ),
        "label": ParagraphStyle(
            "_label", fontSize=7.5, fontName="Helvetica-Bold",
            textColor=BLUE, spaceAfter=1,
        ),
        "value": ParagraphStyle(
            "_value", fontSize=9, fontName="Helvetica", textColor=TEXT,
        ),
        "value_sm": ParagraphStyle(
            "_value_sm", fontSize=8, fontName="Helvetica", textColor=TEXT,
        ),
        "th": ParagraphStyle(
            "_th", fontSize=9, fontName="Helvetica-Bold",
            textColor=WHITE, alignment=TA_CENTER,
        ),
        "td": ParagraphStyle(
            "_td", fontSize=8.5, fontName="Helvetica", textColor=TEXT,
        ),
        "td_c": ParagraphStyle(
            "_td_c", fontSize=8.5, fontName="Helvetica",
            textColor=TEXT, alignment=TA_CENTER,
        ),
        "amount": ParagraphStyle(
            "_amount", fontSize=30, fontName="Helvetica-Bold",
            textColor=NAVY, alignment=TA_CENTER, leading=36,
        ),
        "amount_lbl": ParagraphStyle(
            "_amount_lbl", fontSize=9, fontName="Helvetica",
            textColor=MUTED, alignment=TA_CENTER,
        ),
    }


# ── Footer canvas ──────────────────────────────────────────────────────────────
class _FooterCanvas(canvas.Canvas):
    """Renders a consistent footer (page number + timestamp) on every page."""

    def __init__(self, *args, title: str = "", **kwargs):
        canvas.Canvas.__init__(self, *args, **kwargs)
        self._saved_page_states: list = []
        self._doc_title = title

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        saved = list(self._saved_page_states)
        total = len(saved)
        for page_num, state in enumerate(saved, start=1):
            self.__dict__.update(state)
            self._draw_footer(page_num, total)
            canvas.Canvas.showPage(self)
        canvas.Canvas.save(self)

    def _draw_footer(self, page_num: int, total: int) -> None:
        self.saveState()
        y = 1.1 * cm
        self.setStrokeColor(NAVY)
        self.setLineWidth(0.4)
        self.line(MARGIN, y + 9, PAGE_W - MARGIN, y + 9)
        self.setFont("Helvetica", 6.5)
        self.setFillColor(MUTED)
        now = datetime.now().strftime("%d %B %Y at %H:%M")
        doc_title = self.__dict__.get("_doc_title", "")
        self.drawString(
            MARGIN, y,
            f"{doc_title}  ·  Generated: {now}  ·  Confidential",
        )
        self.drawRightString(PAGE_W - MARGIN, y, f"Page {page_num} of {total}")
        self.restoreState()


# ── Low-level helpers ──────────────────────────────────────────────────────────
def _v(val: Any) -> str:
    """Return value as string, or em-dash when empty."""
    if val is None:
        return "—"
    s = str(val).strip()
    return s or "—"


def _fmt_date(date_str: Optional[str]) -> str:
    if not date_str:
        return "—"
    try:
        dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        return dt.strftime("%d %B %Y")
    except Exception:
        return date_str


def _fmt_phone(
    country_code: Optional[str],
    area_code: Optional[str],
    number: Optional[str],
) -> str:
    parts = [
        f"+{country_code}" if country_code else "",
        area_code or "",
        number or "",
    ]
    result = " ".join(p for p in parts if p)
    return result if result else "—"


def _fmt_amount(amount_str: Optional[str], currency: str = "NZD") -> str:
    """Format a GoCardless amount (smallest currency unit) as a display string."""
    if not amount_str:
        return "—"
    try:
        amount = int(amount_str) / 100
        return f"{currency} {amount:,.2f}"
    except (ValueError, TypeError):
        return f"{currency} {amount_str}"


# ── Reusable layout building blocks ────────────────────────────────────────────
def _banner(left_flowables: list, ref_lines: list, s: dict) -> Table:
    """Full-width navy header banner with title on the left and refs on the right."""
    right = Paragraph("<br/>".join(ref_lines), s["ref"])
    t = Table(
        [[left_flowables, right]],
        colWidths=[INNER_W * 0.62, INNER_W * 0.38],
    )
    t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), NAVY),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING",    (0, 0), (-1, -1), 18),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 18),
        ("LEFTPADDING",   (0, 0), (0, -1),  16),
        ("RIGHTPADDING",  (-1, 0), (-1, -1), 16),
    ]))
    return t


def _section_hdr(title: str, s: dict) -> Table:
    """Blue section heading bar."""
    t = Table([[Paragraph(title, s["section"])]], colWidths=[INNER_W])
    t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), BLUE),
        ("TOPPADDING",    (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING",   (0, 0), (-1, -1), 8),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 8),
    ]))
    return t


def _field_grid(pairs: list, s: dict, cols: int = 2) -> Table:
    """
    Render (label, value) tuples as a grid with `cols` pairs per row.
    cols=1 → single wide pair; cols=2 → two side-by-side pairs (default).
    """
    pairs = list(pairs)
    while len(pairs) % cols != 0:
        pairs.append(("", ""))

    col_w = INNER_W / cols
    lw, vw = col_w * 0.36, col_w * 0.64
    widths = [lw, vw] * cols

    rows = []
    for i in range(0, len(pairs), cols):
        row: list = []
        for j in range(cols):
            lbl, val = pairs[i + j]
            if lbl:
                row.append(Paragraph(lbl.upper(), s["label"]))
                row.append(Paragraph(_v(val), s["value"]))
            else:
                row.extend(["", ""])
        rows.append(row)

    t = Table(rows, colWidths=widths)
    t.setStyle(TableStyle([
        ("VALIGN",        (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING",    (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING",   (0, 0), (-1, -1), 8),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 8),
        ("LINEBELOW",     (0, 0), (-1, -1), 0.3, BORDER),
        ("ROWBACKGROUNDS",(0, 0), (-1, -1), [WHITE, GRAY_BG]),
    ]))
    return t


def _parse_ird(data: dict) -> list:
    """Extract non-empty rows from an IRD dict (keys are string integers)."""
    rows = []
    if not data:
        return rows
    for k in sorted((k for k in data if k.isdigit()), key=int):
        row = data[k]
        if isinstance(row, list) and any(str(v).strip() for v in row if v is not None):
            rows.append(row)
    return rows


def _ird_table(headers: list, rows: list, s: dict) -> Table:
    """Build a styled IRD data table with a navy header row."""
    if not rows:
        empty = Table(
            [[Paragraph("No records found.", s["value_sm"])]],
            colWidths=[INNER_W],
        )
        empty.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1, -1), GRAY_BG),
            ("TOPPADDING",    (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ("LEFTPADDING",   (0, 0), (-1, -1), 10),
        ]))
        return empty

    n = len(headers)
    col_w = INNER_W / n
    header_row = [Paragraph(h, s["th"]) for h in headers]
    data_rows = [
        [
            Paragraph(_v(cell), s["td"] if j == 0 else s["td_c"])
            for j, cell in enumerate(row)
        ]
        for row in rows
    ]
    all_rows = [header_row] + data_rows

    t = Table(all_rows, colWidths=[col_w] * n)
    t.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1,  0), NAVY),
        ("TOPPADDING",    (0, 0), (-1,  0), 7),
        ("BOTTOMPADDING", (0, 0), (-1,  0), 7),
        ("TOPPADDING",    (0, 1), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 1), (-1, -1), 5),
        ("LEFTPADDING",   (0, 0), (-1, -1), 8),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 8),
        ("GRID",          (0, 0), (-1, -1), 0.3, BORDER),
        ("ROWBACKGROUNDS",(0, 1), (-1, -1), [WHITE, LT_BLUE]),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
    ]))
    return t


# ── Public generators ──────────────────────────────────────────────────────────
def generate_client_pdf(client) -> bytes:
    """Return PDF bytes for a client onboarding record."""
    s = _styles()
    buf = io.BytesIO()

    def make_canvas(filename, **kwargs):
        return _FooterCanvas(filename, title="Client Onboarding Record", **kwargs)

    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=MARGIN, rightMargin=MARGIN,
        topMargin=MARGIN, bottomMargin=2.5 * cm,
    )

    full_name = " ".join(filter(None, [client.first_name, client.middle_name, client.last_name]))
    sub_date  = _fmt_date(client.submitted_at)

    story: list = []

    # ── Banner ────────────────────────────────────────────────────────────────
    story.append(_banner(
        left_flowables=[
            Paragraph("CLIENT ONBOARDING RECORD", s["title"]),
            Spacer(1, 4),
            Paragraph(full_name, s["subtitle"]),
        ],
        ref_lines=[
            f"Submission ID: {_v(client.jotform_submission_id)}",
            f"Client ID: {client.client_id}",
            f"Submitted: {sub_date}",
        ],
        s=s,
    ))
    story.append(Spacer(1, 0.4 * cm))

    # ── Personal Information ──────────────────────────────────────────────────
    story.append(_section_hdr("PERSONAL INFORMATION", s))
    story.append(_field_grid([
        ("Full Name",        full_name),
        ("Date of Birth",    client.date_of_birth),
        ("City of Birth",    client.city_of_birth),
        ("Country of Birth", client.country_of_birth),
    ], s))
    story.append(Spacer(1, 0.3 * cm))

    # ── Contact Information ───────────────────────────────────────────────────
    story.append(_section_hdr("CONTACT INFORMATION", s))
    phone = _fmt_phone(client.phone_country_code, client.phone_area_code, client.phone_number)
    story.append(_field_grid([
        ("Email Address", client.email),
        ("Phone Number",  phone),
    ], s))
    story.append(Spacer(1, 0.3 * cm))

    # ── Residential Address ───────────────────────────────────────────────────
    story.append(_section_hdr("RESIDENTIAL ADDRESS", s))
    story.append(_field_grid([
        ("Address Line 1",   client.address_line_1),
        ("Address Line 2",   client.address_line_2),
        ("City",             client.address_city),
        ("State / Province", client.address_state),
        ("Postcode",         client.address_postcode),
        ("",                 ""),
    ], s))
    story.append(Spacer(1, 0.3 * cm))

    # ── Company & Financial Details ───────────────────────────────────────────
    story.append(_section_hdr("COMPANY & FINANCIAL DETAILS", s))
    story.append(_field_grid([
        ("Company / Website",   client.company_website),
        ("Previous Accountant", client.previous_accountant_details),
    ], s))
    story.append(_field_grid([
        ("Financial Goals", client.financial_goals),
    ], s, cols=1))
    story.append(Spacer(1, 0.3 * cm))

    # ── Tax Authorization ─────────────────────────────────────────────────────
    story.append(_section_hdr("TAX AUTHORIZATION", s))
    tax_types = ", ".join(client.tax_types_approved or []) or "—"
    story.append(_field_grid([
        ("Approved Tax Types", tax_types),
        ("Submission IP",      client.submission_ip),
        ("Form Title",         client.form_title),
        ("Submitted At",       sub_date),
    ], s))
    story.append(Spacer(1, 0.3 * cm))

    # ── IRD Registered Individuals ────────────────────────────────────────────
    story.append(_section_hdr("IRD REGISTERED INDIVIDUALS", s))
    ind_rows = _parse_ird(client.ird_individuals or {})
    story.append(_ird_table(["Full Name", "IRD Number"], ind_rows, s))
    story.append(Spacer(1, 0.3 * cm))

    # ── IRD Registered Entities ───────────────────────────────────────────────
    story.append(_section_hdr("IRD REGISTERED ENTITIES", s))
    ent_rows = _parse_ird(client.ird_entities or {})
    story.append(_ird_table(
        ["Entity Name", "IRD Number", "Entity Type", "Additional Info"],
        ent_rows, s,
    ))
    story.append(Spacer(1, 0.3 * cm))

    # ── Authorisation Signature ───────────────────────────────────────────────
    if client.signature_url:
        try:
            _, b64 = client.signature_url.split(",", 1)
            sig_bytes = base64.b64decode(b64)
            story.append(_section_hdr("AUTHORISATION SIGNATURE", s))
            sig_img = Image(io.BytesIO(sig_bytes), width=7 * cm, height=2.5 * cm)
            sig_wrap = Table([[sig_img]], colWidths=[INNER_W])
            sig_wrap.setStyle(TableStyle([
                ("ALIGN",         (0, 0), (-1, -1), "LEFT"),
                ("LEFTPADDING",   (0, 0), (-1, -1), 10),
                ("TOPPADDING",    (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("BACKGROUND",    (0, 0), (-1, -1), GRAY_BG),
                ("BOX",           (0, 0), (-1, -1), 0.5, BORDER),
            ]))
            story.append(sig_wrap)
        except Exception:
            pass

    doc.build(story, canvasmaker=make_canvas)
    return buf.getvalue()


def generate_payment_pdf(payment) -> bytes:
    """Return PDF bytes for a payment record."""
    s = _styles()
    buf = io.BytesIO()

    def make_canvas(filename, **kwargs):
        return _FooterCanvas(filename, title="Payment Record", **kwargs)

    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=MARGIN, rightMargin=MARGIN,
        topMargin=MARGIN, bottomMargin=2.5 * cm,
    )

    full_name   = " ".join(filter(None, [payment.first_name, payment.middle_name, payment.last_name]))
    charge_date = _v(payment.charge_date)

    story: list = []

    # ── Banner ────────────────────────────────────────────────────────────────
    story.append(_banner(
        left_flowables=[
            Paragraph("PAYMENT RECORD", s["title"]),
            Spacer(1, 4),
            Paragraph(f"Client: {full_name}", s["subtitle"]),
        ],
        ref_lines=[
            f"GoCardless ID: {_v(payment.gocardless_id)}",
            f"Client ID: {payment.client_id}",
            f"Charge Date: {charge_date}",
        ],
        s=s,
    ))
    story.append(Spacer(1, 0.5 * cm))

    # ── Amount highlight box ──────────────────────────────────────────────────
    amount_str = _fmt_amount(payment.billing_amount, payment.currency or "NZD")
    amount_tbl = Table(
        [
            [Paragraph("TOTAL PAYMENT AMOUNT", s["amount_lbl"])],
            [Paragraph(amount_str, s["amount"])],
            [Paragraph(_v(payment.description), s["amount_lbl"])],
        ],
        colWidths=[INNER_W],
    )
    amount_tbl.setStyle(TableStyle([
        ("BACKGROUND",    (0, 0), (-1, -1), LT_BLUE),
        ("ALIGN",         (0, 0), (-1, -1), "CENTER"),
        ("TOPPADDING",    (0, 0), (0,  0),  14),
        ("BOTTOMPADDING", (0, 2), (0,  2),  14),
        ("TOPPADDING",    (0, 1), (0,  2),  4),
        ("BOTTOMPADDING", (0, 0), (0,  1),  4),
        ("BOX",           (0, 0), (-1, -1), 1, NAVY),
    ]))
    story.append(amount_tbl)
    story.append(Spacer(1, 0.4 * cm))

    # ── Client Information ────────────────────────────────────────────────────
    story.append(_section_hdr("CLIENT INFORMATION", s))
    story.append(_field_grid([
        ("Full Name",    full_name),
        ("Email Address",payment.email),
        ("Phone Number", payment.phone_number),
        ("Company Name", payment.company_name),
    ], s))
    story.append(Spacer(1, 0.3 * cm))

    # ── Address ───────────────────────────────────────────────────────────────
    story.append(_section_hdr("ADDRESS", s))
    story.append(_field_grid([
        ("Address Line 1", payment.address_line_1),
        ("Address Line 2", payment.address_line_2),
        ("City",           payment.address_city),
        ("State",          payment.address_state),
        ("Postcode",       payment.address_postcode),
        ("Country",        payment.address_country),
    ], s))
    story.append(Spacer(1, 0.3 * cm))

    # ── Payment Details ───────────────────────────────────────────────────────
    story.append(_section_hdr("PAYMENT DETAILS", s))
    story.append(_field_grid([
        ("GoCardless ID", payment.gocardless_id),
        ("Charge Date",   charge_date),
        ("Currency",      payment.currency),
        ("Description",   payment.description),
    ], s))
    story.append(Spacer(1, 0.3 * cm))

    # ── Reference Information ─────────────────────────────────────────────────
    story.append(_section_hdr("REFERENCE INFORMATION", s))
    story.append(_field_grid([
        ("Payment Record ID", payment.id),
        ("Client ID",         payment.client_id),
    ], s))

    doc.build(story, canvasmaker=make_canvas)
    return buf.getvalue()
