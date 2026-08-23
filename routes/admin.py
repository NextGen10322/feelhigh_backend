import os
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func, distinct
from pydantic import BaseModel
from passlib.context import CryptContext
from jose import jwt, JWTError

from db import get_db
import models
import schemas
from routes.auth import create_token, SECRET_KEY, ALGORITHM
from routes.products import generate_product_code

router = APIRouter(prefix="/admin", tags=["Master Admin"])

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

ADMIN_EMAIL = os.getenv("ADMIN_EMAIL")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")


# ---------- ADMIN LOGIN ----------

@router.post("/login")
def admin_login(payload: schemas.SellerLogin, db: Session = Depends(get_db)):
    if payload.email != ADMIN_EMAIL or payload.password != ADMIN_PASSWORD:
        raise HTTPException(status_code=401, detail="Invalid admin credentials")
    token = create_token({"sub": "admin", "role": "admin"})
    return {"access_token": token, "token_type": "bearer", "role": "admin"}


def get_current_admin(token: str):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        if payload.get("role") != "admin":
            raise HTTPException(status_code=403, detail="Admin access required")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")


# ===================== DASHBOARD (Section 13) =====================

@router.get("/dashboard-stats")
def dashboard_stats(db: Session = Depends(get_db)):
    total_orders = db.query(models.Order).count()
    total_sales = db.query(func.sum(models.Order.total)).scalar() or 0
    total_customers = db.query(models.User).count()
    total_sellers = db.query(models.Seller).count()
    active_products = db.query(models.Product).filter(models.Product.is_active == True).count()
    pending_orders = db.query(models.Order).filter(
        models.Order.status != models.OrderStatus.DELIVERED,
        models.Order.status != models.OrderStatus.CANCELLED,
        models.Order.status != models.OrderStatus.PAYMENT_INCOMPLETE,
    ).count()
    completed_orders = db.query(models.Order).filter(
        models.Order.status == models.OrderStatus.DELIVERED
    ).count()

    return {
        "total_orders": total_orders,
        "total_sales": total_sales,
        "total_customers": total_customers,
        "total_sellers": total_sellers,
        "active_products": active_products,
        "pending_orders": pending_orders,
        "completed_orders": completed_orders,
    }


# ===================== USERS (Section 13) =====================

@router.get("/users")
def list_users(db: Session = Depends(get_db)):
    users = db.query(models.User).all()
    result = []
    for u in users:
        total_orders = db.query(models.Order).filter(models.Order.user_id == u.id).count()
        result.append({
            "id": u.id,
            "name": u.name,
            "email": u.email,
            "phone": u.phone,
            "gender": u.gender,
            "address": u.address,
            "total_orders": total_orders,
            "is_banned": u.is_banned,
            "created_at": u.created_at,
        })
    return result


@router.put("/users/{user_id}/toggle-ban")
def toggle_user_ban(user_id: int, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_banned = not user.is_banned
    db.commit()
    return {"message": "User status updated", "is_banned": user.is_banned}


# ===================== SELLERS (Section 5 + 13) =====================

class SellerCreate(BaseModel):
    name: str
    email: str
    phone: str
    password: str


@router.post("/create-seller", response_model=schemas.SellerOut)
def create_seller(payload: SellerCreate, db: Session = Depends(get_db)):
    existing = db.query(models.Seller).filter(models.Seller.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Seller email already exists")

    seller = models.Seller(
        name=payload.name,
        email=payload.email,
        phone=payload.phone,
        password_hash=pwd_context.hash(payload.password),
        password_plain=payload.password,
    )
    db.add(seller)
    db.commit()
    db.refresh(seller)
    return seller


@router.get("/sellers")
def list_sellers(db: Session = Depends(get_db)):
    sellers = db.query(models.Seller).all()
    result = []
    for s in sellers:
        total_products = db.query(models.Product).filter(models.Product.seller_id == s.id).count()
        orders_received = db.query(func.count(distinct(models.OrderItem.order_id))).filter(
            models.OrderItem.seller_id == s.id
        ).scalar() or 0
        completed_orders = (
            db.query(func.count(distinct(models.OrderItem.order_id)))
            .join(models.Order, models.Order.id == models.OrderItem.order_id)
            .filter(models.OrderItem.seller_id == s.id, models.Order.status == models.OrderStatus.DELIVERED)
            .scalar() or 0
        )
        result.append({
            "id": s.id,
            "name": s.name,
            "email": s.email,
            "phone": s.phone,
            "password_plain": s.password_plain,
            "is_active": s.is_active,
            "total_products": total_products,
            "orders_received": orders_received,
            "completed_orders": completed_orders,
        })
    return result


@router.put("/sellers/{seller_id}/toggle-active")
def toggle_seller(seller_id: int, db: Session = Depends(get_db)):
    seller = db.query(models.Seller).filter(models.Seller.id == seller_id).first()
    if not seller:
        raise HTTPException(status_code=404, detail="Seller not found")
    seller.is_active = not seller.is_active
    db.commit()
    return {"message": "Seller status updated", "is_active": seller.is_active}


# ===================== PRODUCTS (Admin can also add, requested) =====================

class AdminProductCreate(BaseModel):
    name: str
    category_id: int
    seller_id: Optional[int] = None
    price: float
    discount: Optional[float] = 0
    quantity: int
    image_1: Optional[str] = None
    image_2: Optional[str] = None
    image_3: Optional[str] = None
    description: Optional[str] = None
    customization_available: Optional[bool] = False


@router.post("/products")
def admin_add_product(payload: AdminProductCreate, db: Session = Depends(get_db)):
    category = db.query(models.Category).filter(models.Category.id == payload.category_id).first()
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")

    if payload.seller_id is not None:
        seller = db.query(models.Seller).filter(models.Seller.id == payload.seller_id).first()
        if not seller:
            raise HTTPException(status_code=404, detail="Seller not found")

    product_code = generate_product_code(db, category.name)

    product = models.Product(
        product_code=product_code,
        name=payload.name,
        category_id=payload.category_id,
        seller_id=payload.seller_id,
        price=payload.price,
        discount=payload.discount,
        quantity=payload.quantity,
        image_1=payload.image_1,
        image_2=payload.image_2,
        image_3=payload.image_3,
        description=payload.description,
        customization_available=payload.customization_available,
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


@router.get("/products")
def admin_list_products(db: Session = Depends(get_db)):
    products = db.query(models.Product).all()
    result = []
    for p in products:
        result.append({
            "id": p.id,
            "product_code": p.product_code,
            "name": p.name,
            "category": p.category.name if p.category else None,
            "seller": p.seller.name if p.seller else "Admin (No Seller)",
            "price": p.price,
            "discount": p.discount,
            "quantity": p.quantity,
            "customization_available": p.customization_available,
            "is_active": p.is_active,
        })
    return result


@router.put("/products/{product_id}", response_model=schemas.ProductOut)
def admin_update_product(product_id: int, payload: schemas.ProductUpdate, db: Session = Depends(get_db)):
    product = db.query(models.Product).filter(models.Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    if payload.price is not None:
        product.price = payload.price
    if payload.discount is not None:
        product.discount = payload.discount
    if payload.quantity is not None:
        product.quantity = payload.quantity
    if payload.is_active is not None:
        product.is_active = payload.is_active
    db.commit()
    db.refresh(product)
    return product


@router.delete("/products/{product_id}")
def admin_delete_product(product_id: int, db: Session = Depends(get_db)):
    product = db.query(models.Product).filter(models.Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    db.delete(product)
    db.commit()
    return {"message": "Product deleted"}


# ===================== ORDERS MONITORING (Section 14) =====================

@router.get("/orders")
def list_all_orders(db: Session = Depends(get_db)):
    orders = db.query(models.Order).order_by(models.Order.created_at.desc()).all()
    result = []
    for o in orders:
        customer_name = o.user.name if o.user else o.guest_name
        seller_names = list({
            item.product.seller.name
            for item in o.items
            if item.product and item.product.seller
        })
        payment = db.query(models.Payment).filter(models.Payment.order_id == o.id).order_by(models.Payment.created_at.desc()).first()
        payment_status = payment.status if payment else "pending"

        result.append({
            "id": o.id,
            "order_code": o.order_code,
            "customer_name": customer_name,
            "sellers": seller_names,
            "amount": o.total,
            "status": o.status,
            "payment_status": payment_status,
            "created_at": o.created_at,
        })
    return result


@router.get("/orders/{order_id}")
def get_order_detail(order_id: int, db: Session = Depends(get_db)):
    order = db.query(models.Order).filter(models.Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    items = []
    for item in order.items:
        images = [img.image_url for img in item.customization_images]
        items.append({
            "product_name": item.product.name if item.product else None,
            "seller_name": item.product.seller.name if item.product and item.product.seller else None,
            "quantity": item.quantity,
            "price": item.price,
            "final_price": item.final_price,
            "is_customized": item.is_customized,
            "customization_instructions": item.customization_instructions,
            "whatsapp_number": item.whatsapp_number,
            "customization_images": images,
        })

    payment = db.query(models.Payment).filter(models.Payment.order_id == order.id).order_by(models.Payment.created_at.desc()).first()
    payment_status = payment.status if payment else "pending"

    logs = db.query(models.OrderStatusLog).filter(
        models.OrderStatusLog.order_id == order.id
    ).order_by(models.OrderStatusLog.changed_at).all()

    return {
        "id": order.id,
        "order_code": order.order_code,
        "customer_name": order.user.name if order.user else order.guest_name,
        "guest_phone": order.guest_phone,
        "guest_email": order.guest_email,
        "guest_address": order.guest_address,
        "subtotal": order.subtotal,
        "delivery_charge": order.delivery_charge,
        "discount": order.discount,
        "platform_fee_total": order.platform_fee_total or 0,
        "total": order.total,
        "payment_method": order.payment_method,
        "payment_status": payment_status,
        "status": order.status,
        "delivery_boy_name": order.delivery_boy_name,
        "delivery_boy_phone": order.delivery_boy_phone,
        "created_at": order.created_at,
        "items": items,
        "status_history": [{"status": log.status, "changed_at": log.changed_at} for log in logs],
    }



# ===================== PLATFORM FEE =====================

@router.get("/platform-fee", response_model=schemas.PlatformSettingsOut)
def get_platform_fee(db: Session = Depends(get_db)):
    settings = db.query(models.PlatformSettings).first()
    if not settings:
        settings = models.PlatformSettings(platform_fee=10.0)
        db.add(settings)
        db.commit()
        db.refresh(settings)
    return settings


@router.put("/platform-fee", response_model=schemas.PlatformSettingsOut)
def update_platform_fee(payload: schemas.PlatformSettingsUpdate, db: Session = Depends(get_db)):
    settings = db.query(models.PlatformSettings).first()
    if not settings:
        settings = models.PlatformSettings()
        db.add(settings)

    settings.platform_fee = payload.platform_fee
    db.commit()
    db.refresh(settings)
    return settings



class OrderTrackingUpdate(BaseModel):
    status: str
    delivery_boy_name: Optional[str] = None
    delivery_boy_phone: Optional[str] = None


@router.put("/orders/{order_id}/tracking")
def update_order_tracking(order_id: int, payload: OrderTrackingUpdate, db: Session = Depends(get_db)):
    order = db.query(models.Order).filter(models.Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    valid_statuses = [s.value for s in models.OrderStatus]
    if payload.status not in valid_statuses:
        raise HTTPException(status_code=400, detail="Invalid status")

    order.status = payload.status

    if payload.status == "shipping":
        if payload.delivery_boy_name is not None:
            order.delivery_boy_name = payload.delivery_boy_name
        if payload.delivery_boy_phone is not None:
            order.delivery_boy_phone = payload.delivery_boy_phone

    db.add(models.OrderStatusLog(order_id=order.id, status=payload.status))
    db.commit()
    return {"message": "Order tracking updated", "status": order.status}


@router.put("/orders/{order_id}/cancel")
def cancel_order_for_no_payment(order_id: int, db: Session = Depends(get_db)):
    order = db.query(models.Order).filter(models.Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    order.status = models.OrderStatus.PAYMENT_INCOMPLETE
    db.add(models.OrderStatusLog(order_id=order.id, status="payment_incomplete"))
    db.commit()
    return {"message": "Order marked as payment incomplete", "status": order.status}


# ===================== SELLER KYC PROFILE =====================

@router.get("/sellers/{seller_id}/profile")
def get_seller_kyc_profile(seller_id: int, db: Session = Depends(get_db)):
    seller = db.query(models.Seller).filter(models.Seller.id == seller_id).first()
    if not seller:
        raise HTTPException(status_code=404, detail="Seller not found")

    profile = db.query(models.SellerProfile).filter(models.SellerProfile.seller_id == seller_id).first()

    return {
        "seller_name": seller.name,
        "seller_email": seller.email,
        "seller_phone": seller.phone,
        "full_name": profile.full_name if profile else None,
        "company_name": profile.company_name if profile else None,
        "address": profile.address if profile else None,
        "pan_image_url": profile.pan_image_url if profile else None,
        "aadhar_image_url": profile.aadhar_image_url if profile else None,
        "upi_id": profile.upi_id if profile else None,
        "qr_image_url": profile.qr_image_url if profile else None,
        "bank_account_number": profile.bank_account_number if profile else None,
        "bank_ifsc": profile.bank_ifsc if profile else None,
        "bank_holder_name": profile.bank_holder_name if profile else None,
        "updated_at": profile.updated_at if profile else None,
    }


# ===================== SELLER PAYOUTS =====================

@router.get("/payouts")
def list_payouts(db: Session = Depends(get_db)):
    payouts = db.query(models.SellerPayout).order_by(models.SellerPayout.created_at.desc()).all()
    result = []
    for p in payouts:
        due_at = p.created_at + timedelta(hours=24)
        result.append({
            "id": p.id,
            "order_code": p.order.order_code if p.order else None,
            "seller_id": p.seller_id,
            "seller_name": p.seller.name if p.seller else None,
            "seller_upi_id": p.seller.profile.upi_id if (p.seller and p.seller.profile) else None,
            "amount": p.amount,
            "status": p.status,
            "created_at": p.created_at,
            "due_at": due_at,
            "is_overdue": p.status == "pending" and datetime.utcnow() > due_at,
            "paid_at": p.paid_at,
        })
    return result


@router.put("/payouts/{payout_id}/mark-paid")
def mark_payout_paid(payout_id: int, db: Session = Depends(get_db)):
    payout = db.query(models.SellerPayout).filter(models.SellerPayout.id == payout_id).first()
    if not payout:
        raise HTTPException(status_code=404, detail="Payout not found")

    payout.status = models.PayoutStatus.PAID
    payout.paid_at = datetime.utcnow()
    db.commit()
    return {"message": "Payout marked as paid"}
