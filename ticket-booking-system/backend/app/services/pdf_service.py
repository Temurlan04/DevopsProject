import io
from typing import Any, Dict

from reportlab.lib import colors
from reportlab.lib.pagesizes import A5
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from app.services.qr_service import generate_qr_png_bytes


def generate_ticket_pdf(ticket_info: Dict[str, Any]) -> bytes:
    buffer = io.BytesIO()
    width, height = A5
    pdf = canvas.Canvas(buffer, pagesize=A5)
    pdf.setTitle(f"Ticket {ticket_info['ticket_number']}")

    # Top header banner
    pdf.setFillColor(colors.HexColor("#1d4ed8"))
    pdf.rect(0, height - 34 * mm, width, 34 * mm, fill=1, stroke=0)

    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawString(14 * mm, height - 15 * mm, "TICKET BOOKING SYSTEM")
    pdf.setFont("Helvetica", 10)
    pdf.drawString(14 * mm, height - 23 * mm, "Official E-Ticket  |  Present QR Code at Entry")

    # Event details
    y = height - 48 * mm
    pdf.setFillColor(colors.HexColor("#0f172a"))
    pdf.setFont("Helvetica-Bold", 14)
    pdf.drawString(14 * mm, y, str(ticket_info.get("event_title", "Event"))[:48])

    y -= 9 * mm
    pdf.setFont("Helvetica", 10)
    pdf.setFillColor(colors.HexColor("#334155"))
    rows = [
        ("Date & Time", str(ticket_info.get("event_datetime", ""))),
        ("Venue", str(ticket_info.get("venue_name", ""))),
        ("Address", str(ticket_info.get("venue_address", ""))),
        ("Section / Row / Seat", f"{ticket_info.get('section', '-')}  |  Row {ticket_info.get('row_name', '-')}  |  Seat {ticket_info.get('seat_number', '-')}"),
        ("Ticket Category", str(ticket_info.get("category_name", "Standard"))),
        ("Price", f"{ticket_info.get('price', '0.00')} {ticket_info.get('currency', 'USD')}"),
        ("Booking Ref", str(ticket_info.get("booking_reference", ""))),
        ("Ticket Number", str(ticket_info.get("ticket_number", ""))),
        ("Attendee", str(ticket_info.get("holder_name", ""))),
    ]
    for label, value in rows:
        pdf.setFont("Helvetica-Bold", 9)
        pdf.drawString(14 * mm, y, f"{label}:")
        pdf.setFont("Helvetica", 9)
        pdf.drawString(52 * mm, y, value[:46])
        y -= 7 * mm

    # Divider
    pdf.setStrokeColor(colors.HexColor("#cbd5e1"))
    pdf.setDash(3, 3)
    pdf.line(14 * mm, y - 3 * mm, width - 14 * mm, y - 3 * mm)
    pdf.setDash()

    # QR code
    qr_bytes = generate_qr_png_bytes(ticket_info["qr_code"])
    qr_img = ImageReader(io.BytesIO(qr_bytes))
    qr_size = 42 * mm
    pdf.drawImage(qr_img, (width - qr_size) / 2, 16 * mm, width=qr_size, height=qr_size)

    pdf.setFont("Helvetica", 8)
    pdf.setFillColor(colors.HexColor("#64748b"))
    pdf.drawCentredString(width / 2, 10 * mm, f"Verification Code: {ticket_info['ticket_number']}")

    pdf.showPage()
    pdf.save()
    return buffer.getvalue()
