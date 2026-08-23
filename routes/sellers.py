from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from jose import jwt, JWTError

from db import get_db
import models
import schemas
from routes.auth import SECRET_KEY, ALGORITHM
from typing import Optional
from pydantic import BaseModel

router = APIRouter(prefix="/sellers", tags=["Seller"])

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/seller-login")


def get_current_seller(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        if payload.get("role") != "seller":
            raise HTTPException(status_code=403, detail="Seller access required")
        seller_id = int(payload.get("sub"))
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    seller = db.query(models.Seller).filter(models.Seller.id == seller_id).first()
    if not seller:
        raise HTTPException(status_code=404, detail="Seller not found")
    return seller


@router.get("/me", response_model=schemas.SellerProfileOut)
def get_my_profile(current_seller: models.Seller = Depends(get_current_seller)):
    return current_seller


# ---------- SELLER: MY ORDERS ----------

@router.get("/my-orders")
def get_my_orders(
    db: Session = Depends(get_db),
    current_seller: models.Seller = Depends(get_current_seller),
):
    order_items = db.query(models.OrderItem).filter(
        models.OrderItem.seller_id == current_seller.id
    ).all()

    result = []
    for item in order_items:
        order = item.order
        images = [img.image_url for img in item.customization_images]
        result.append({
            "order_item_id": item.id,
            "order_id": order.id,
            "order_code": order.order_code,
            "product_name": item.product.name if item.product else None,
            "quantity": item.quantity,
            "final_price": item.final_price,
            "is_customized": item.is_customized,
            "customization_instructions": item.customization_instructions,
            "whatsapp_number": item.whatsapp_number,
            "customization_images": images,
            "customer_name": order.user.name if order.user else order.guest_name,
            "customer_phone": order.guest_phone,
            "customer_address": order.guest_address,
            "status": order.status,
            "payment_method": order.payment_method,
            "rejection_reason": order.rejection_reason,
            "created_at": order.created_at,
        })

    result.sort(key=lambda x: x["created_at"], reverse=True)
    return result


class SellerOrderTrackingUpdate(BaseModel):
    status: str
    delivery_boy_name: Optional[str] = None
    delivery_boy_phone: Optional[str] = None


@router.put("/orders/{order_id}/tracking")
def seller_update_order_tracking(
    order_id: int,
    payload: SellerOrderTrackingUpdate,
    db: Session = Depends(get_db),
    current_seller: models.Seller = Depends(get_current_seller),
):
    # Confirm this order belongs to seller's product
    has_item = db.query(models.OrderItem).filter(
        models.OrderItem.order_id == order_id,
        models.OrderItem.seller_id == current_seller.id,
    ).first()
    if not has_item:
        raise HTTPException(status_code=403, detail="Not your order")

    order = db.query(models.Order).filter(models.Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    if order.status in ("cancelled", "payment_incomplete"):
        raise HTTPException(status_code=400, detail="This order cannot be updated")

    allowed_statuses = ["accepted", "packing", "shipping", "delivered"]
    if payload.status not in allowed_statuses:
        raise HTTPException(status_code=400, detail="Invalid status for seller update")

    order.status = payload.status

    if payload.status == "shipping":
        if payload.delivery_boy_name is not None:
            order.delivery_boy_name = payload.delivery_boy_name
        if payload.delivery_boy_phone is not None:
            order.delivery_boy_phone = payload.delivery_boy_phone

    db.add(models.OrderStatusLog(order_id=order.id, status=f"{payload.status} (by seller: {current_seller.name})"))
    db.commit()
    return {"message": "Order tracking updated", "status": order.status}


# ---------- SELLER: KYC PROFILE ----------

@router.get("/my-profile", response_model=schemas.SellerProfileOut)
def get_my_kyc_profile(db: Session = Depends(get_db), current_seller: models.Seller = Depends(get_current_seller)):
    profile = db.query(models.SellerProfile).filter(models.SellerProfile.seller_id == current_seller.id).first()
    if not profile:
        return schemas.SellerProfileOut()
    return profile


@router.put("/my-profile", response_model=schemas.SellerProfileOut)
def update_my_kyc_profile(
    payload: schemas.SellerProfileUpdate,
    db: Session = Depends(get_db),
    current_seller: models.Seller = Depends(get_current_seller),
):
    profile = db.query(models.SellerProfile).filter(models.SellerProfile.seller_id == current_seller.id).first()
    if not profile:
        profile = models.SellerProfile(seller_id=current_seller.id)
        db.add(profile)

    for field, value in payload.dict(exclude_unset=True).items():
        setattr(profile, field, value)

    db.commit()
    db.refresh(profile)
    return profile


# ---------- SELLER: MY PAYOUTS ----------

@router.get("/my-payouts")
def get_my_payouts(db: Session = Depends(get_db), current_seller: models.Seller = Depends(get_current_seller)):
    payouts = db.query(models.SellerPayout).filter(
        models.SellerPayout.seller_id == current_seller.id
    ).order_by(models.SellerPayout.created_at.desc()).all()

    result = []
    for p in payouts:
        result.append({
            "id": p.id,
            "order_code": p.order.order_code if p.order else None,
            "amount": p.amount,
            "status": p.status,
            "created_at": p.created_at,
            "paid_at": p.paid_at,
        })
    return result


@router.get("/my-income-summary")
def get_my_income_summary(db: Session = Depends(get_db), current_seller: models.Seller = Depends(get_current_seller)):
    payouts = db.query(models.SellerPayout).filter(models.SellerPayout.seller_id == current_seller.id).all()

    total_earned = sum(p.amount for p in payouts if p.status == "paid")
    pending_amount = sum(p.amount for p in payouts if p.status == "pending")

    return {
        "total_earned": total_earned,
        "pending_amount": pending_amount,
        "total_orders": len(payouts),
    }


@router.get("/my-reviews")
def get_my_product_reviews(db: Session = Depends(get_db), current_seller: models.Seller = Depends(get_current_seller)):
    reviews = (
        db.query(models.ProductReview)
        .join(models.Product, models.Product.id == models.ProductReview.product_id)
        .filter(models.Product.seller_id == current_seller.id)
        .order_by(models.ProductReview.created_at.desc())
        .all()
    )

    result = []
    for r in reviews:
        result.append({
            "id": r.id,
            "product_name": r.product.name if r.product else None,
            "reviewer_email": r.reviewer_email,
            "rating": r.rating,
            "comment": r.comment,
            "created_at": r.created_at,
        })
    return result

