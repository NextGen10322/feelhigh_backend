from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from db import get_db
import models
import schemas
from routes.sellers import get_current_seller

router = APIRouter(prefix="/products", tags=["Products"])


def generate_product_code(db: Session, category_name: str) -> str:
    prefix = f"FH-{category_name[:4].upper()}"
    count = db.query(models.Product).filter(
        models.Product.product_code.like(f"{prefix}-%")
    ).count()
    next_number = str(count + 1).zfill(5)
    return f"{prefix}-{next_number}"


# ---------- SELLER: ADD PRODUCT ----------

@router.post("/", response_model=schemas.ProductOut)
def add_product(
    payload: schemas.ProductCreate,
    db: Session = Depends(get_db),
    current_seller: models.Seller = Depends(get_current_seller),
):
    category = db.query(models.Category).filter(models.Category.id == payload.category_id).first()
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")

    product_code = generate_product_code(db, category.name)

    product = models.Product(
        product_code=product_code,
        name=payload.name,
        category_id=payload.category_id,
        seller_id=current_seller.id,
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


# ---------- SELLER: LIST OWN PRODUCTS (static path - must be defined before dynamic routes) ----------

@router.get("/my-products", response_model=list[schemas.ProductOut])
def list_my_products(
    db: Session = Depends(get_db),
    current_seller: models.Seller = Depends(get_current_seller),
):
    return db.query(models.Product).filter(models.Product.seller_id == current_seller.id).all()


# ---------- SELLER: EDIT PRODUCT ----------

@router.put("/{product_id}", response_model=schemas.ProductOut)
def update_product(
    product_id: int,
    payload: schemas.ProductUpdate,
    db: Session = Depends(get_db),
    current_seller: models.Seller = Depends(get_current_seller),
):
    product = db.query(models.Product).filter(
        models.Product.id == product_id, models.Product.seller_id == current_seller.id
    ).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found for this seller")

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


# ---------- SELLER: DELETE PRODUCT ----------

@router.delete("/{product_id}")
def delete_product(
    product_id: int,
    db: Session = Depends(get_db),
    current_seller: models.Seller = Depends(get_current_seller),
):
    product = db.query(models.Product).filter(
        models.Product.id == product_id, models.Product.seller_id == current_seller.id
    ).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found for this seller")
    db.delete(product)
    db.commit()
    return {"message": "Product deleted"}


# ---------- PUBLIC: ALL ACTIVE PRODUCTS (static path) ----------

@router.get("/", response_model=list[schemas.ProductOut])
def list_all_products(db: Session = Depends(get_db)):
    return db.query(models.Product).filter(models.Product.is_active == True).all()


# ---------- PUBLIC: PRODUCTS BY CATEGORY (static-prefixed path) ----------

@router.get("/category/{category_id}", response_model=list[schemas.ProductOut])
def get_products_by_category(category_id: int, db: Session = Depends(get_db)):
    return db.query(models.Product).filter(
        models.Product.category_id == category_id, models.Product.is_active == True
    ).all()


@router.get("/platform-fee")
def get_public_platform_fee(db: Session = Depends(get_db)):
    settings = db.query(models.PlatformSettings).first()
    return {"platform_fee": settings.platform_fee if settings else 10.0}


# ---------- PUBLIC: SINGLE PRODUCT (dynamic path - placed at the bottom) ----------

@router.get("/{product_id}", response_model=schemas.ProductOut)
def get_product_detail(product_id: int, db: Session = Depends(get_db)):
    product = db.query(models.Product).filter(
        models.Product.id == product_id, models.Product.is_active == True
    ).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product