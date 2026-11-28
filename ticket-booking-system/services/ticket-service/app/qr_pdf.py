import base64
import hashlib
import hmac
import io
import json
import os
from typing import Any, Dict

import qrcode
from reportlab.lib import colors
from reportlab.lib.pagesizes import A5
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

TICKET_SIGNING_SECRET = os.getenv("TICKET_SIGNING_SECRET", "dev-ticket-signing-secret-change-in-production")


def create_qr_token(ticket_number: str, event_id: str) -> str:
    raw = json.dumps({"tn": ticket_number, "ev": event_id}, separators=(",", ":")).encode()
    b64 = base64.urlsafe_b64encode(raw).decode().rstrip("=")
    sig = hmac.new(TICKET_SIGNING_SECRET.encode(), b64.encode(), hashlib.sha256).hexdigest()[:24]
    return f"TBS.{b64}.{sig}"


def verify_qr_token(token: str) -> Dict[str, Any] | None:
    try:
        parts = token.strip().split(".")
        if len(parts) != 3 or parts[0] != "TBS":
            return None
        _, b64, sig = parts
        expected = hmac.new(TICKET_SIGNING_SECRET.encode(), b64.encode(), hashlib.sha256).hexdigest()[:24]
        if not hmac.compare_digest(expected, sig):
            return None
        pad = "=" * (-len(b64) % 4)
        return json.loads(base64.urlsafe_b64decode(b64 + pad).decode())
    except Exception:
        return None


def generate_qr_png(data: str) -> bytes:
    qr = qrcode.QRCode(version=1, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=8, border=2)
    qr.add_data(data)
    qr.make(fit=True)
    buf = io.BytesIO()
    qr.make_image(fill_color="black", back_color="white").save(buf, format="PNG")
    return buf.getvalue()


def generate_qr_base64(data: str) -> str:
    return f"data:image/png;base64,{base64.b64encode(generate_qr_png(data)).decode()}"


def build_ticket_pdf(info: Dict[str, Any]) -> bytes:
    buf = io.BytesIO()
    w, h = A5
    pdf = canvas.Canvas(buf, pagesize=A5)
    pdf.setTitle(f"Ticket {info['ticket_number']}")

    pdf.setFillColor(colors.HexColor("#1d4ed8"))
    pdf.rect(0, h - 34 * mm, w, 34 * mm, fill=1, stroke=0)
    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawString(14 * mm, h - 15 * mm, "TICKET BOOKING SYSTEM")
    pdf.setFont("Helvetica", 10)
    pdf.drawString(14 * mm, h - 23 * mm, "Official E-Ticket  |  Present QR Code at Entry")

    y = h - 48 * mm
    pdf.setFillColor(colors.HexColor("#0f172a"))
    pdf.setFont("Helvetica-Bold", 14)
    pdf.drawString(14 * mm, y, str(info.get("event_title", ""))[:46])
    y -= 9 * mm

    rows = [
        ("Date & Time", info.get("event_datetime", "")),
        ("Venue", info.get("venue_name", "")),
        ("Address", info.get("venue_address", "")),
        ("Seat", f"{info.get('section', '')} | Row {info.get('row_name', '')} | Seat {info.get('seat_number', '')}"),
        ("Category", info.get("category_name", "")),
        ("Price", f"{info.get('price', '0.00')} {info.get('currency', 'USD')}"),
        ("Booking Ref", info.get("booking_reference", "")),
        ("Ticket #", info.get("ticket_number", "")),
        ("Attendee", info.get("holder_name", "")),
    ]
    pdf.setFillColor(colors.HexColor("#334155"))
    for label, val in rows:
        pdf.setFont("Helvetica-Bold", 9)
        pdf.drawString(14 * mm, y, f"{label}:")
        pdf.setFont("Helvetica", 9)
        pdf.drawString(48 * mm, y, str(val)[:48])
        y -= 7 * mm

    qr_img = ImageReader(io.BytesIO(generate_qr_png(info["qr_code"])))
    qr_size = 42 * mm
    pdf.drawImage(qr_img, (w - qr_size) / 2, 16 * mm, width=qr_size, height=qr_size)
    pdf.setFont("Helvetica", 8)
    pdf.drawCentredString(w / 2, 10 * mm, f"Code: {info['ticket_number']}")
    pdf.showPage()
    pdf.save()
    return buf.getvalue()
