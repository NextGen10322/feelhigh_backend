from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from db import get_db
import models
import schemas

router = APIRouter(prefix="/orders", tags=["Orders"])


def generate_order_code(db: Session) -> str:
    today_str = datetime.utcnow().strftime("%Y%m%d")
    prefix = f"FH{today_str}"
    count = db.query(models.Order).filter(models.Order.order_code.like(f"{prefix}%")).count()
    next_number = str(count + 1).zfill(4)
    return f"{prefix}{next_number}"


# ---------- CUSTOMER: PLACE ORDER (guest or logged-in) ----------

@router.post("/", response_model=schemas.OrderOut)
def create_order(payload: schemas.OrderCreate, db: Session = Depends(get_db)):
    if not payload.items:
        raise HTTPException(status_code=400, detail="Cart is empty")

    # Fetch platform fee
    settings = db.query(models.PlatformSettings).first()
    platform_fee_per_item = settings.platform_fee if settings else 10.0

    subtotal = 0
    total_quantity = 0
    validated_items = []

    for item in payload.items:
        product = db.query(models.Product).filter(
            models.Product.id == item.product_id, models.Product.is_active == True
        ).first()
        if not product:
            raise HTTPException(status_code=404, detail=f"Product {item.product_id} not found")
        if product.quantity < item.quantity:
            raise HTTPException(status_code=400, detail=f"Not enough stock for {product.name}")

        final_price = (product.price - (product.discount or 0)) * item.quantity
        subtotal += final_price
        total_quantity += item.quantity

        validated_items.append({
            "product": product,
            "quantity": item.quantity,
            "price": product.price,
            "discount": product.discount or 0,
            "final_price": final_price,
            "is_customized": item.is_customized,
            "customization_instructions": item.customization_instructions,
            "whatsapp_number": item.whatsapp_number,
            "customization_image_urls": item.customization_image_urls or [],
        })

    platform_fee_total = platform_fee_per_item * total_quantity
    delivery_charge = 0
    total = subtotal + platform_fee_total
    order_code = generate_order_code(db)

    order = models.Order(
        order_code=order_code,
        user_id=payload.user_id,
        guest_name=payload.guest_name,
        guest_email=payload.guest_email,
        guest_phone=payload.guest_phone,
        guest_address=payload.guest_address,
        guest_pin_code=payload.guest_pin_code,
        guest_city=payload.guest_city,
        guest_state=payload.guest_state,
        subtotal=subtotal,
        delivery_charge=delivery_charge,
        discount=0,
        platform_fee_total=platform_fee_total,
        total=total,
        payment_method=payload.payment_method,
        status=models.OrderStatus.PLACED,
    )
    db.add(order)
    db.flush()

    db.add(models.Payment(order_id=order.id, amount=total, status=models.PaymentStatus.PENDING))
    db.add(models.OrderStatusLog(order_id=order.id, status="placed"))


    for item_data in validated_items:
        product = item_data["product"]

        order_item = models.OrderItem(
            order_id=order.id,
            product_id=product.id,
            seller_id=product.seller_id,
            quantity=item_data["quantity"],
            price=item_data["price"],
            discount=item_data["discount"],
            final_price=item_data["final_price"],
            is_customized=item_data["is_customized"],
            customization_instructions=item_data["customization_instructions"],
            whatsapp_number=item_data["whatsapp_number"],
        )
        db.add(order_item)
        db.flush()

        for img_url in item_data["customization_image_urls"]:
            db.add(models.CustomizationImage(order_item_id=order_item.id, image_url=img_url))

        product.quantity -= item_data["quantity"]

    # Seller-wise payout records creation (excluding platform fee)
    seller_totals = {}
    for item_data in validated_items:
        seller_id = item_data["product"].seller_id
        if seller_id:  # If admin product, seller_id is None, no payout required
            seller_totals[seller_id] = seller_totals.get(seller_id, 0) + item_data["final_price"]

    for seller_id, amount in seller_totals.items():
        db.add(models.SellerPayout(order_id=order.id, seller_id=seller_id, amount=amount))

    db.commit()
    db.refresh(order)
    return order




# ---------- CUSTOMER: TRACK ORDER (Order ID + Phone/Email) ----------

@router.post("/track")
def track_order(payload: schemas.OrderTrackRequest, db: Session = Depends(get_db)):
    order = db.query(models.Order).filter(models.Order.order_code == payload.order_code).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    if payload.phone_or_email not in (order.guest_phone, order.guest_email):
        raise HTTPException(status_code=403, detail="Phone/Email does not match this order")

    logs = db.query(models.OrderStatusLog).filter(
        models.OrderStatusLog.order_id == order.id
    ).order_by(models.OrderStatusLog.changed_at).all()

    return {
        "order_code": order.order_code,
        "status": order.status,
        "payment_method": order.payment_method,
        "created_at": order.created_at,
        "total": order.total,
        "delivery_boy_name": order.delivery_boy_name,
        "delivery_boy_phone": order.delivery_boy_phone,
        "status_history": [{"status": log.status, "changed_at": log.changed_at} for log in logs],
    }