
"""
app/services/receipt_pdf.py

Generates a downloadable PDF payment receipt once an invoice is confirmed.
Designed to match the FIRO Receipt HTML template (v2) layout. Pure Python
(reportlab) so it works without Chromium/Playwright.

All transaction fields come from verified server-side Payment data. A receipt
is only produced for a confirmed, on-chain payment (see receipt_available()).
"""
from __future__ import annotations

import io
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas

from app.models.models import Payment, PaymentStatus, User

_BRAND_DIR = Path(__file__).resolve().parents[2] / "static" / "images" / "brand"
_FIRO_LOGO_PNG = _BRAND_DIR / "firo-logo-dark.png"
_FIRO_LOGO_SVG = _BRAND_DIR / "firo-logo-dark.svg"
_FIROGATE_LOGO_PNG = _BRAND_DIR / "firogate-logo.png"
_FIROGATE_LOGO_SVG = _BRAND_DIR / "firogate-logo.svg"
_FIROGATE_WATERMARK_PNG = _BRAND_DIR / "firogate-logo-watermark.png"

_INK = colors.HexColor("#17191c")
_MUTED = colors.HexColor("#5e6268")
_LINE = colors.HexColor("#d7d9dc")
_SECTION_LINE = colors.HexColor("#33363a")


def receipt_available(p: Payment) -> bool:
    """A receipt only makes sense once a payment is actually confirmed -
    never for pending/confirming/expired/cancelled/failed, where there is
    nothing yet to certify."""
    return p.status == PaymentStatus.confirmed and bool(p.confirmed_at)


def _fmt_firo(v: float | None) -> str:
    if not v:
        return "0.00000000"
    return f"{float(v):.8f}"


def _crypto_label(address_type: str | None) -> str:
    return "Spark (Firo)" if (address_type or "spark") == "spark" else "Transparent (Firo)"


def _split_day_date_time(dt: datetime) -> tuple[str, str, str]:
    """Day name, date, and time, all separately. Always rendered in UTC (the
    timezone Payment.confirmed_at is stored in) and labeled as such, so the
    receipt is unambiguous regardless of where it's opened."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    dt = dt.astimezone(timezone.utc)
    day_name = dt.strftime("%A")
    date_str = dt.strftime("%Y-%m-%d")
    time_str = dt.strftime("%H:%M:%S UTC")
    return day_name, date_str, time_str


def _validated_payment(payment: Payment) -> None:
    if not receipt_available(payment):
        raise ValueError("Receipt is only available once a payment is confirmed.")
    if not payment.id:
        raise ValueError("Payment ID is missing.")
    if not payment.confirmed_at:
        raise ValueError("Confirmed timestamp is missing.")
    amount = payment.amount_received if payment.amount_received is not None else payment.amount_firo
    if amount is None or float(amount) <= 0:
        raise ValueError("Confirmed amount is missing.")


def _draw_image_fit(c: canvas.Canvas, path: Path, x: float, y: float, max_w: float, max_h: float, *, anchor: str = "left") -> None:
    if not path.exists():
        return
    try:
        img = ImageReader(str(path))
        iw, ih = img.getSize()
    except Exception:
        return
    if not iw or not ih:
        return
    scale = min(max_w / iw, max_h / ih)
    w, h = iw * scale, ih * scale
    draw_x = x
    if anchor == "right":
        draw_x = x + max_w - w
    elif anchor == "center":
        draw_x = x + (max_w - w) / 2
    c.drawImage(img, draw_x, y, width=w, height=h, mask="auto", preserveAspectRatio=True)


def _text(c: canvas.Canvas, x: float, y: float, s: str, *, font: str = "Helvetica", size: float = 10, color= _INK) -> None:
    c.setFillColor(color)
    c.setFont(font, size)
    c.drawString(x, y, s)


def _ellipsis(s: str, max_chars: int) -> str:
    s = "" if s is None else str(s)
    if len(s) <= max_chars:
        return s
    return s[: max_chars - 1] + "…"


def build_receipt_pdf(payment: Payment, merchant: User | None, explorer_url: str | None = None) -> bytes:
    """Render a confirmed payment receipt as an A4 PDF (v2 FIRO receipt design)."""
    _validated_payment(payment)

    store_name = ((merchant.app_name if merchant else None) or "").strip() or "FiroGate Store"
    day_name, date_str, time_str = _split_day_date_time(payment.confirmed_at)
    amount = payment.amount_received if payment.amount_received is not None else payment.amount_firo
    crypto = _crypto_label(getattr(payment, "address_type", None))
    txid = (payment.txid or "").strip()
    order_id = (payment.order_id or "").strip()
    description = (payment.order_description or "").strip()
    generated_on = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    W, H = A4

    # Outer white sheet on light background feel (full A4 white)
    c.setFillColor(colors.white)
    c.rect(0, 0, W, H, fill=1, stroke=0)

    # Watermark: FiroGate logo, very low opacity, center-right (behind content)
    wm_size = W * 0.48
    wm_x = W - wm_size * 0.52
    wm_y = H * 0.30
    _draw_image_fit(c, _FIROGATE_WATERMARK_PNG, wm_x, wm_y, wm_size, wm_size, anchor="center")

    margin_x = W * 0.061
    top = H - H * 0.067
    content_w = W - margin_x * 2

    # Header
    header_bottom = top - 72
    # FIRO logo
    _draw_image_fit(c, _FIRO_LOGO_PNG, margin_x, top - 58, 210, 58, anchor="left")

    # vertical divider
    div_x = margin_x + content_w * 0.48
    c.setStrokeColor(_INK)
    c.setLineWidth(1.5)
    c.line(div_x, header_bottom + 8, div_x, top - 2)

    # right header text
    right_cx = div_x + (margin_x + content_w - div_x) / 2
    c.setFillColor(_INK)
    c.setFont("Helvetica-Bold", 22)
    c.drawCentredString(right_cx, top - 24, "Payment Receipt")
    c.setFont("Helvetica", 9)
    c.drawCentredString(right_cx, top - 44, "F I R O   P A Y M E N T")

    # header bottom line
    c.setStrokeColor(_INK)
    c.setLineWidth(1.5)
    c.line(margin_x, header_bottom, margin_x + content_w, header_bottom)

    y = header_bottom - 34

    def section_title(title: str, icon: str = "doc"):
        nonlocal y
        icon_x = margin_x + 4
        icon_y = y - 10
        text_x = icon_x
        if icon == "doc":
            c.setFillColor(_INK)
            c.roundRect(icon_x, icon_y, 18, 20, 2, fill=1, stroke=0)
            c.setStrokeColor(colors.white)
            c.setLineWidth(1.2)
            for yy in (icon_y + 13, icon_y + 9, icon_y + 5):
                c.line(icon_x + 4, yy, icon_x + 14, yy)
            text_x = icon_x + 28
        elif icon == "link":
            c.saveState()
            c.setStrokeColor(_INK)
            c.setLineWidth(2)
            c.setFillColor(colors.white)
            c.roundRect(icon_x + 1, icon_y + 6, 10, 10, 3, fill=0, stroke=1)
            c.roundRect(icon_x + 8, icon_y + 1, 10, 10, 3, fill=0, stroke=1)
            c.restoreState()
            text_x = icon_x + 28
        # icon == "none" -> no icon, text starts at margin
        c.setFillColor(_INK)
        c.setFont("Helvetica-Bold", 14)
        c.drawString(text_x, y - 2, title)
        # line after title
        title_w = pdfmetrics.stringWidth(title, "Helvetica-Bold", 14)
        line_x = text_x + title_w + 10
        line_end = margin_x + content_w
        c.setStrokeColor(_SECTION_LINE)
        c.setLineWidth(1)
        c.line(line_x, y + 3, line_end, y + 3)
        y -= 28

    def row(label: str, value: str, *, mono: bool = False, last: bool = False):
        nonlocal y
        row_h = 28
        c.setFillColor(_MUTED)
        c.setFont("Helvetica", 10.5)
        c.drawString(margin_x + 8, y - 8, label)
        c.setFillColor(_INK)
        if mono:
            # smaller mono-ish rendering; reportlab standard fonts don't include monospace by default except Courier
            c.setFont("Courier", 8.2)
        else:
            c.setFont("Helvetica-Bold", 11.5)
        max_w = content_w * 0.67
        val = "" if value is None else str(value)
        # fit value
        while val and pdfmetrics.stringWidth(val, c._fontname, c._fontsize) > max_w:
            val = val[:-2] + "…"
            if len(val) <= 2:
                break
        c.drawString(margin_x + content_w * 0.30, y - 8, val)
        c.setStrokeColor(_LINE)
        c.setLineWidth(0.6)
        c.line(margin_x + 4, y - row_h + 10, margin_x + content_w - 4, y - row_h + 10)
        y -= row_h

    section_title("Transaction Details", "doc")
    row("Store", _ellipsis(store_name, 60))
    row("Day", day_name)
    row("Date", date_str)
    row("Time", time_str)
    row("Cryptocurrency", crypto)
    row("Amount Confirmed", f"{_fmt_firo(amount)} FIRO")
    if order_id:
        row("Order ID", _ellipsis(order_id, 64))
    if description:
        row("Description", _ellipsis(description, 64))

    y -= 18
    section_title("Payment Information", "none")
    row("Payment ID", payment.id, mono=True)
    if txid:
        row("Transaction ID", txid, mono=True)

    # Status row (custom with badge)
    row_h = 28
    c.setFillColor(_MUTED)
    c.setFont("Helvetica", 10.5)
    c.drawString(margin_x + 8, y - 8, "Status")
    # badge
    badge_x = margin_x + content_w * 0.30
    badge_y = y - 16
    badge_w = 108
    badge_h = 22
    c.setFillColor(_INK)
    c.roundRect(badge_x, badge_y, badge_w, badge_h, 11, fill=1, stroke=0)
    # check circle
    c.setFillColor(colors.white)
    c.circle(badge_x + 13, badge_y + 11, 7, fill=1, stroke=0)
    c.setStrokeColor(_INK)
    c.setLineWidth(1.4)
    pth = c.beginPath()
    pth.moveTo(badge_x + 9.5, badge_y + 10.5)
    pth.lineTo(badge_x + 12.2, badge_y + 7.8)
    pth.lineTo(badge_x + 16.8, badge_y + 14.2)
    c.drawPath(pth, stroke=1, fill=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 10.5)
    c.drawString(badge_x + 28, badge_y + 7, "Confirmed")
    c.setStrokeColor(_LINE)
    c.setLineWidth(0.6)
    c.line(margin_x + 4, y - row_h + 10, margin_x + content_w - 4, y - row_h + 10)
    y -= row_h

    # Verify section
    if txid and explorer_url:
        y -= 18
        box_h = 52
        box_y = y - box_h
        c.setFillColor(colors.HexColor("#f2f2f3"))
        c.roundRect(margin_x, box_y, content_w, box_h, 6, fill=1, stroke=0)
        # shield icon
        sx = margin_x + 18
        sy = box_y + box_h / 2
        c.setStrokeColor(_INK)
        c.setLineWidth(1.8)
        shield = c.beginPath()
        shield.moveTo(sx, sy + 14)
        shield.lineTo(sx + 12, sy + 9)
        shield.lineTo(sx + 12, sy - 1)
        shield.curveTo(sx + 12, sy - 9, sx + 6, sy - 14, sx, sy - 17)
        shield.curveTo(sx - 6, sy - 14, sx - 12, sy - 9, sx - 12, sy - 1)
        shield.lineTo(sx - 12, sy + 9)
        shield.close()
        c.drawPath(shield, stroke=1, fill=0)
        check = c.beginPath()
        check.moveTo(sx - 5, sy - 1)
        check.lineTo(sx - 1, sy - 5)
        check.lineTo(sx + 6, sy + 4)
        c.drawPath(check, stroke=1, fill=0)
        # text
        c.setFillColor(_INK)
        c.setFont("Helvetica-Bold", 10.5)
        c.drawString(sx + 28, box_y + box_h - 18, "Verify this transaction:")
        c.setFont("Helvetica", 7.8)
        url_text = explorer_url
        max_url_w = content_w - 70
        while url_text and pdfmetrics.stringWidth(url_text, "Helvetica", 7.8) > max_url_w:
            url_text = url_text[:-2] + "…"
        c.drawString(sx + 28, box_y + 14, url_text)
        y = box_y - 18
    else:
        y -= 18

    # Powered by FIRO
    c.setStrokeColor(_SECTION_LINE)
    c.setLineWidth(0.8)
    line_y = y + 4
    label = "Powered by FIRO"
    c.setFont("Helvetica", 10)
    lw = pdfmetrics.stringWidth(label, "Helvetica", 10)
    gap = 14
    center = margin_x + content_w / 2
    c.line(margin_x, line_y, center - lw / 2 - gap, line_y)
    c.setFillColor(_INK)
    c.drawCentredString(center, y, label)
    c.line(center + lw / 2 + gap, line_y, margin_x + content_w, line_y)
    y -= 28

    # Footer
    c.setFillColor(_MUTED)
    c.setFont("Helvetica", 8.5)
    c.drawString(margin_x + 4, y, f"Generated on FiroGate on {generated_on}.")
    c.drawString(margin_x + 4, y - 12, "This receipt certifies a confirmed, on-chain Firo payment.")

    # FiroGate logo right side
    _draw_image_fit(c, _FIROGATE_LOGO_PNG, margin_x + content_w - 150, y - 28, 150, 44, anchor="right")

    # Bottom-left corner triangle
    c.setFillColor(_INK)
    p1 = c.beginPath()
    p1.moveTo(0, 0)
    p1.lineTo(140, 0)
    p1.lineTo(0, 95)
    p1.close()
    c.drawPath(p1, fill=1, stroke=0)
    c.setFillColor(colors.white)
    p2 = c.beginPath()
    p2.moveTo(0, 18)
    p2.lineTo(112, 0)
    p2.lineTo(98, 0)
    p2.lineTo(0, 30)
    p2.close()
    c.drawPath(p2, fill=1, stroke=0)
    p3 = c.beginPath()
    p3.moveTo(0, 52)
    p3.lineTo(58, 0)
    p3.lineTo(46, 0)
    p3.lineTo(0, 62)
    p3.close()
    c.drawPath(p3, fill=1, stroke=0)

    c.showPage()
    c.save()
    return buf.getvalue()
