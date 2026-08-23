from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from db import get_db
import models
import schemas

router = APIRouter(prefix="/payments", tags=["Payments"])


# ---------- PUBLIC: GET QR/UPI SETTINGS (for display on checkout page) ----------

@router.get("/settings", response_model=schemas.PaymentSettingsOut)
def get_payment_settings(db: Session = Depends(get_db)):
    settings = db.query(models.PaymentSettings).first()
    if not settings:
        return {"qr_image_url": None, "upi_id": None}
    return settings


# ---------- ADMIN: UPDATE QR/UPI SETTINGS ----------

@router.put("/settings", response_model=schemas.PaymentSettingsOut)
def update_payment_settings(payload: schemas.PaymentSettingsUpdate, db: Session = Depends(get_db)):
    settings = db.query(models.PaymentSettings).first()
    if not settings:
        settings = models.PaymentSettings()
        db.add(settings)

    if payload.qr_image_url is not None:
        settings.qr_image_url = payload.qr_image_url
    if payload.upi_id is not None:
        settings.upi_id = payload.upi_id

    db.commit()
    db.refresh(settings)
    return settings


# ---------- CUSTOMER: SUBMIT PAYMENT CONFIRMATION ----------

@router.post("/", response_model=schemas.PaymentOut)
def submit_payment(payload: schemas.PaymentCreate, db: Session = Depends(get_db)):
    order = db.query(models.Order).filter(models.Order.id == payload.order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    payment = db.query(models.Payment).filter(models.Payment.order_id == payload.order_id).first()
    if payment:
        payment.amount = payload.amount
        if payload.utr_reference:
            payment.utr_reference = payload.utr_reference
    else:
        payment = models.Payment(
            order_id=payload.order_id,
            amount=payload.amount,
            utr_reference=payload.utr_reference,
        )
        db.add(payment)

    db.commit()
    db.refresh(payment)
    return payment


# ---------- ADMIN: LIST ALL PAYMENTS (with customer details) ----------

@router.get("/")
def list_payments(db: Session = Depends(get_db)):
    # Auto-create Payment rows for any existing orders missing a Payment record
    existing_payment_order_ids = db.query(models.Payment.order_id).subquery()
    orders_without_payment = db.query(models.Order).filter(
        ~models.Order.id.in_(existing_payment_order_ids)
    ).all()
    
    for o in orders_without_payment:
        db.add(models.Payment(order_id=o.id, amount=o.total, status=models.PaymentStatus.PENDING))
    if orders_without_payment:
        db.commit()

    payments = db.query(models.Payment).order_by(models.Payment.created_at.desc()).all()
    result = []
    for p in payments:
        order = p.order
        result.append({
            "id": p.id,
            "order_id": p.order_id,
            "order_code": order.order_code if order else None,
            "customer_name": order.user.name if (order and order.user) else (order.guest_name if order else None),
            "customer_phone": order.guest_phone if order else None,
            "customer_email": order.guest_email if order else None,
            "payment_method": order.payment_method if order else "online",
            "amount": p.amount,
            "utr_reference": p.utr_reference,
            "status": p.status,
            "created_at": p.created_at,
        })
    return result


# ---------- ADMIN: VERIFY/REJECT PAYMENT ----------

@router.put("/{payment_id}/status")
def update_payment_status(payment_id: int, status: str, db: Session = Depends(get_db)):
    payment = db.query(models.Payment).filter(models.Payment.id == payment_id).first()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")

    valid_statuses = [s.value for s in models.PaymentStatus]
    if status not in valid_statuses:
        raise HTTPException(status_code=400, detail="Invalid status")

    payment.status = status
    
    order = payment.order
    if order and status == "rejected":
        order.status = models.OrderStatus.PAYMENT_INCOMPLETE
        db.add(models.OrderStatusLog(order_id=order.id, status="payment_incomplete"))

    db.commit()
    return {"message": "Payment status updated", "status": payment.status}