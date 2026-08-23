from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from jose import jwt, JWTError

from db import get_db
import models
import schemas
from routes.auth import SECRET_KEY, ALGORITHM

router = APIRouter(prefix="/users", tags=["User"])

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        if payload.get("role") != "user":
            raise HTTPException(status_code=403, detail="User access required")
        user_id = int(payload.get("sub"))
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    user = db.query(models.User).filter(models.User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.is_banned:
        raise HTTPException(status_code=403, detail="Your account has been banned")
    return user


@router.get("/me", response_model=schemas.UserOut)
def get_my_profile(current_user: models.User = Depends(get_current_user)):
    return current_user


@router.get("/my-orders")
def get_my_orders(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    orders = db.query(models.Order).filter(models.Order.user_id == current_user.id).order_by(
        models.Order.created_at.desc()
    ).all()

    result = []
    for o in orders:
        result.append({
            "id": o.id,
            "order_code": o.order_code,
            "total": o.total,
            "status": o.status,
            "created_at": o.created_at,
            "items": [
                {
                    "product_name": item.product.name if item.product else None,
                    "product_image": (item.product.image_1 or item.product.image_2 or item.product.image_3) if item.product else None,
                    "quantity": item.quantity,
                }
                for item in o.items
            ],
        })
    return result

from datetime import datetime, timedelta

CANCELLABLE_STATUSES = ["placed", "accepted", "packing"]

@router.put("/orders/{order_id}/cancel")
def cancel_my_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    order = db.query(models.Order).filter(
        models.Order.id == order_id, models.Order.user_id == current_user.id
    ).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    if order.status not in CANCELLABLE_STATUSES:
        raise HTTPException(status_code=400, detail="This order can no longer be cancelled")

    if datetime.utcnow() - order.created_at > timedelta(hours=24):
        raise HTTPException(status_code=400, detail="24 hour cancellation window has passed")

    order.status = models.OrderStatus.CANCELLED
    db.add(models.OrderStatusLog(order_id=order.id, status="cancelled"))
    db.commit()
    return {"message": "Order cancelled", "status": order.status}