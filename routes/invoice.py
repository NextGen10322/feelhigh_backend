import io
import os
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
import requests
from PIL import Image

from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor, white
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

from db import get_db
import models

LOGO_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "feelhigh_logo.png")

router = APIRouter(prefix="/invoice", tags=["Invoice"])

BRAND_DARK = HexColor("#0f172a")
BRAND_RED = HexColor("#ef4444")
LIGHT_GREY = HexColor("#f8fafc")
BORDER_GREY = HexColor("#e5e7eb")
TEXT_GREY = HexColor("#6b7280")
TEXT_DARK = HexColor("#374151")


def fetch_image(url):
    try:
        if not url:
            return None

        img_data = None
        base_dir = os.path.dirname(os.path.dirname(__file__))

        # 1. Check if url contains uploads directory path (e.g. /uploads/abc.jpg)
        if "uploads/" in str(url) or "uploads\\" in str(url):
            filename = str(url).split("uploads/")[-1].split("uploads\\")[-1].split("?")[0]
            local_path = os.path.join(base_dir, "uploads", filename)
            if os.path.exists(local_path):
                img_data = local_path

        # 2. Check if url is a direct local file path on disk
        if not img_data and isinstance(url, str) and os.path.exists(url):
            img_data = url

        # 3. Fallback to HTTP request if not found locally
        if not img_data and isinstance(url, str):
            fetch_url = url
            if fetch_url.startswith("/"):
                fetch_url = f"http://127.0.0.1:8000{fetch_url}"
            if fetch_url.startswith("http://") or fetch_url.startswith("https://"):
                res = requests.get(fetch_url, timeout=6)
                if res.status_code == 200:
                    img_data = io.BytesIO(res.content)

        if not img_data:
            return None

        pil_img = Image.open(img_data)
        if pil_img.mode in ("RGBA", "LA", "P"):
            background = Image.new("RGB", pil_img.size, (255, 255, 255))
            if pil_img.mode == "P":
                pil_img = pil_img.convert("RGBA")
            background.paste(pil_img, mask=pil_img.split()[-1] if pil_img.mode == "RGBA" else None)
            pil_img = background
        elif pil_img.mode != "RGB":
            pil_img = pil_img.convert("RGB")

        img_byte_arr = io.BytesIO()
        pil_img.save(img_byte_arr, format="JPEG", quality=90)
        img_byte_arr.seek(0)

        return ImageReader(img_byte_arr)
    except Exception as e:
        print(f"Error fetching/processing image for invoice: {e}")
        return None


@router.get("/{order_code}")
def download_invoice(order_code: str, db: Session = Depends(get_db)):
    order = db.query(models.Order).filter(models.Order.order_code == order_code).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    payment = db.query(models.Payment).filter(models.Payment.order_id == order.id).first()

    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    margin = 40
    content_w = width - (2 * margin)

    # ---------- HEADER BAND ----------
    c.setFillColor(BRAND_DARK)
    c.rect(0, height - 95, width, 95, fill=True, stroke=False)

    c.setFont("Helvetica-Bold", 24)
    c.setFillColor(BRAND_RED)
    c.drawString(margin, height - 50, "FEEL")
    c.setFillColor(white)
    c.drawString(margin + c.stringWidth("FEEL", "Helvetica-Bold", 24), height - 50, "HIGH")

    c.setFillColor(HexColor("#cbd5e1"))
    c.setFont("Helvetica", 9)
    c.drawString(margin, height - 66, "Premium Printing Solutions")
    c.drawString(margin, height - 79, "feelhighpvtltd@gmail.com  |  +91 6290517745")

    # Logo image in top-right of header band
    if os.path.exists(LOGO_PATH):
        try:
            logo_img = ImageReader(LOGO_PATH)
            logo_size = 70
            c.drawImage(logo_img, width - margin - logo_size, height - 90, width=logo_size, height=logo_size, preserveAspectRatio=True, mask='auto')
        except Exception:
            pass

    # ---------- ORDER INFO BOX ----------
    y = height - 115
    box_h = 62
    c.setFillColor(LIGHT_GREY)
    c.roundRect(margin, y - box_h, content_w, box_h, 6, fill=True, stroke=False)

    payment_id = payment.utr_reference if (payment and payment.utr_reference) else (
        "COD" if order.payment_method == "cod" else "Pending Verification"
    )
    payment_label = "Cash on Delivery" if order.payment_method == "cod" else "Online (UPI)"

    col1_x = margin + 15
    col2_x = margin + content_w / 2 + 10
    ly = y - 22

    for label, value in [("Order ID:", order.order_code), ("Date & Time:", order.created_at.strftime("%d %b %Y, %I:%M %p"))]:
        c.setFillColor(BRAND_DARK)
        c.setFont("Helvetica-Bold", 8.5)
        c.drawString(col1_x, ly, label)
        c.setFont("Helvetica", 8.5)
        c.setFillColor(TEXT_DARK)
        c.drawString(col1_x + 78, ly, str(value))
        ly -= 20

    ly = y - 22
    for label, value in [("Payment Method:", payment_label), ("Payment ID:", str(payment_id))]:
        c.setFillColor(BRAND_DARK)
        c.setFont("Helvetica-Bold", 8.5)
        c.drawString(col2_x, ly, label)
        c.setFont("Helvetica", 8.5)
        c.setFillColor(TEXT_DARK)
        c.drawString(col2_x + 85, ly, str(value))
        ly -= 20

    # ---------- BILL TO ----------
    y = y - box_h - 25
    c.setFillColor(BRAND_DARK)
    c.setFont("Helvetica-Bold", 10.5)
    c.drawString(margin, y, "Bill To")
    c.setStrokeColor(BRAND_RED)
    c.setLineWidth(1.5)
    c.line(margin, y - 4, margin + 55, y - 4)

    customer_name = order.user.name if order.user else order.guest_name
    y -= 18
    c.setFont("Helvetica", 8.5)
    c.setFillColor(TEXT_DARK)
    address_line = f"{order.guest_address}, {order.guest_city or ''} {order.guest_state or ''} {order.guest_pin_code or ''}".strip()
    for line in [f"{customer_name}", f"{order.guest_email}  |  {order.guest_phone}", address_line]:
        c.drawString(margin, y, line[:95])
        y -= 13

    # ---------- PRODUCT TABLE HEADER ----------
    y -= 12
    c.setFillColor(BRAND_DARK)
    c.rect(margin, y - 20, content_w, 20, fill=True, stroke=False)
    c.setFillColor(white)
    c.setFont("Helvetica-Bold", 8.5)
    img_col = margin + 8
    name_col = margin + 65
    qty_col = margin + content_w - 150
    price_col = margin + content_w - 100
    total_col = margin + content_w - 8

    c.drawString(name_col, y - 14, "Product")
    c.drawCentredString(qty_col, y - 14, "Qty")
    c.drawRightString(price_col, y - 14, "Price")
    c.drawRightString(total_col, y - 14, "Total")

    y -= 20

    # ---------- PRODUCT ROWS ----------
    for item in order.items:
        has_custom_note = item.is_customized and item.customization_instructions
        row_h = 70 if has_custom_note else 50

        c.setFillColor(white)
        c.setStrokeColor(BORDER_GREY)
        c.setLineWidth(0.7)
        c.rect(margin, y - row_h, content_w, row_h, fill=True, stroke=True)

        # Product image (small thumbnail) — try image_1, image_2, image_3, or customization image
        img_url = None
        if item.product:
            img_url = item.product.image_1 or item.product.image_2 or item.product.image_3
        if not img_url and item.customization_images:
            img_url = item.customization_images[0].image_url

        img = fetch_image(img_url)
        img_box_size = 42
        if img:
            try:
                c.drawImage(
                    img, img_col, y - img_box_size - 6,
                    width=img_box_size, height=img_box_size,
                    preserveAspectRatio=True
                )
            except Exception as e:
                print(f"Error drawing image on invoice canvas: {e}")
                pass
        else:
            c.setFillColor(LIGHT_GREY)
            c.rect(img_col, y - img_box_size - 6, img_box_size, img_box_size, fill=True, stroke=False)
            c.setFillColor(TEXT_GREY)
            c.setFont("Helvetica", 6)
            c.drawCentredString(img_col + img_box_size / 2, y - img_box_size / 2 - 6, "No Image")

        # Name + code
        c.setFillColor(BRAND_DARK)
        c.setFont("Helvetica-Bold", 9)
        c.drawString(name_col, y - 16, (item.product.name if item.product else "Product")[:26])
        c.setFont("Helvetica", 7)
        c.setFillColor(TEXT_GREY)
        c.drawString(name_col, y - 27, f"Code: {item.product.product_code if item.product else '-'}")
        c.drawString(name_col, y - 37, "Customized Product" if item.is_customized else "Standard Product")

        # Customer's customization note — small highlighted box
        if has_custom_note:
            note_y = y - 60
            c.setFillColor(HexColor("#fef2f2"))
            c.roundRect(name_col, note_y - 4, content_w - (name_col - margin) - 15, 16, 3, fill=True, stroke=False)
            c.setFillColor(HexColor("#7f1d1d"))
            c.setFont("Helvetica-Oblique", 7)
            note_text = item.customization_instructions[:80]
            c.drawString(name_col + 5, note_y, f"Note: {note_text}")

        # Qty / Price / Total
        c.setFillColor(TEXT_DARK)
        c.setFont("Helvetica", 9)
        c.drawCentredString(qty_col, y - 16, str(item.quantity))
        c.drawRightString(price_col, y - 16, f"Rs.{item.price:.0f}")
        c.setFillColor(BRAND_DARK)
        c.setFont("Helvetica-Bold", 9)
        c.drawRightString(total_col, y - 16, f"Rs.{item.final_price:.0f}")

        y -= row_h

    # ---------- TOTALS (right-aligned, clean box) ----------
    y -= 20
    totals_box_w = 220
    totals_x = margin + content_w - totals_box_w
    label_x = totals_x + 10
    value_x = margin + content_w - 10

    rows = [
        ("Subtotal", order.subtotal),
        ("Platform Fee", order.platform_fee_total),
        ("Delivery Charge", order.delivery_charge),
    ]
    row_height = 18
    totals_top = y
    totals_body_h = row_height * len(rows)

    c.setFillColor(LIGHT_GREY)
    c.roundRect(totals_x, totals_top - totals_body_h, totals_box_w, totals_body_h, 4, fill=True, stroke=False)

    ty = totals_top - 13
    for label, val in rows:
        c.setFillColor(TEXT_DARK)
        c.setFont("Helvetica", 9)
        c.drawString(label_x, ty, label)
        c.drawRightString(value_x, ty, f"Rs.{val:.2f}")
        ty -= row_height

    grand_y = totals_top - totals_body_h - 26
    c.setFillColor(BRAND_RED)
    c.roundRect(totals_x, grand_y, totals_box_w, 26, 4, fill=True, stroke=False)
    c.setFillColor(white)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(label_x, grand_y + 9, "Grand Total")
    c.drawRightString(value_x, grand_y + 9, f"Rs.{order.total:.2f}")

    # ---------- DELIVERY NOTE ----------
    note_y = grand_y - 30
    c.setFillColor(HexColor("#eff6ff"))
    c.roundRect(margin, note_y - 20, content_w, 34, 5, fill=True, stroke=False)
    c.setFillColor(BRAND_DARK)
    c.setFont("Helvetica-Bold", 8.5)
    c.drawCentredString(width / 2, note_y - 2, "Hopefully your product will be delivered within 7 days.")
    c.setFont("Helvetica", 8)
    c.setFillColor(TEXT_DARK)
    c.drawCentredString(width / 2, note_y - 14, "If any changes are needed, please contact us at +91 6290517745")

    # ---------- FOOTER ----------
    c.setFillColor(TEXT_GREY)
    c.setFont("Helvetica", 7.5)
    c.drawCentredString(width / 2, 30, "Thank you for shopping with FeelHigh!  |  feelhighpvtltd@gmail.com")
    c.setFont("Helvetica-Oblique", 6.5)
    c.drawCentredString(width / 2, 20, f"Invoice generated on {datetime.utcnow().strftime('%d %b %Y, %I:%M %p')} UTC")

    c.showPage()
    c.save()
    buffer.seek(0)

    return StreamingResponse(
        buffer,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=invoice_{order.order_code}.pdf"},
    )