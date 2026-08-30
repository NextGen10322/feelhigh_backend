from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from passlib.context import CryptContext
from jose import jwt

from db import get_db
import models
import schemas

router = APIRouter(prefix="/auth", tags=["Auth"])

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

SECRET_KEY = "changeme-secret-key"   
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 1 day (24 hours)


def create_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


# ---------- USER REGISTER (Section 3 - optional) ----------

@router.post("/register", response_model=schemas.UserOut)
def register_user(payload: schemas.UserCreate, db: Session = Depends(get_db)):
    existing = db.query(models.User).filter(
        (models.User.email == payload.email) | (models.User.phone == payload.phone)
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email or phone already registered")

    user = models.User(
        name=payload.name,
        email=payload.email,
        phone=payload.phone,
        gender=payload.gender,
        address=payload.address,
        password_hash=pwd_context.hash(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


# ---------- USER LOGIN (email/phone + password) ----------

@router.post("/login")
def login_user(payload: schemas.UserLogin, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(
        (models.User.email == payload.email_or_phone) |
        (models.User.phone == payload.email_or_phone)
    ).first()

    if not user or not pwd_context.verify(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_token({"sub": str(user.id), "role": "user"})
    return {"access_token": token, "token_type": "bearer", "role": "user"}


# ---------- SELLER LOGIN (no register - Master Admin creates seller) ----------

@router.post("/seller-login")
def login_seller(payload: schemas.SellerLogin, db: Session = Depends(get_db)):
    seller = db.query(models.Seller).filter(models.Seller.email == payload.email).first()

    if not seller or not pwd_context.verify(payload.password, seller.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    if not seller.is_active:
        raise HTTPException(status_code=403, detail="Seller account is deactivated")

    token = create_token({"sub": str(seller.id), "role": "seller"})
    return {"access_token": token, "token_type": "bearer", "role": "seller"}